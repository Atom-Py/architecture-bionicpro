from asyncio import to_thread
from io import BytesIO
from json import dumps

from minio import Minio
from minio.commonconfig import ENABLED, Filter
from minio.error import S3Error
from minio.lifecycleconfig import Expiration, LifecycleConfig, Rule
from urllib3.exceptions import HTTPError

from config.settings import settings


class StorageError(Exception):
    pass


class ReportStorage:
    """
    Generated reports in the S3 bucket.

    Nginx reads objects anonymously from inside the compose network, the
    S3 port is not published. Old report versions expire by a lifecycle
    rule.
    """

    def __init__(self) -> None:
        self._client = Minio(
            settings.S3_ENDPOINT,
            access_key=settings.S3_ACCESS_KEY,
            secret_key=settings.S3_SECRET_KEY,
            secure=settings.S3_SECURE,
        )
        self._ready = False

    async def exists(self, key: str) -> bool:
        await self._prepare()
        try:
            await to_thread(self._client.stat_object, settings.S3_BUCKET, key)
        except S3Error as error:
            if error.code == "NoSuchKey":
                return False
            raise StorageError(str(error)) from error
        except HTTPError as error:
            raise StorageError(str(error)) from error
        return True

    async def put(self, key: str, data: bytes) -> None:
        await self._prepare()
        try:
            await to_thread(
                self._client.put_object,
                settings.S3_BUCKET,
                key,
                BytesIO(data),
                len(data),
                content_type="application/json",
            )
        except (S3Error, HTTPError) as error:
            raise StorageError(str(error)) from error

    async def _prepare(self) -> None:
        """
        Creates the bucket with its policy and lifecycle rule once.
        """

        if self._ready:
            return
        try:
            await to_thread(self._create_bucket)
        except (S3Error, HTTPError) as error:
            raise StorageError(str(error)) from error
        self._ready = True

    def _create_bucket(self) -> None:
        bucket = settings.S3_BUCKET
        if not self._client.bucket_exists(bucket):
            self._client.make_bucket(bucket)
        policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": ["*"]},
                    "Action": ["s3:GetObject"],
                    "Resource": [f"arn:aws:s3:::{bucket}/*"],
                },
            ],
        }
        self._client.set_bucket_policy(bucket, dumps(policy))
        rule = Rule(
            ENABLED,
            rule_filter=Filter(prefix=""),
            rule_id="expire-old-reports",
            expiration=Expiration(days=settings.S3_REPORT_TTL_DAYS),
        )
        self._client.set_bucket_lifecycle(bucket, LifecycleConfig([rule]))


storage = ReportStorage()
