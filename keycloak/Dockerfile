FROM quay.io/keycloak/keycloak:21.1

# Yandex ID identity provider (keycloak-russian-providers for Keycloak 21.1)
# with the dependencies listed in its readme
ADD --checksum=sha256:33744ca23d33c622254c3e02e6a79b4e8c02d08d39cc90dcdc7100f8ddb3ab1b --chmod=644 \
  https://repo1.maven.org/maven2/ru/playa/keycloak/keycloak-russian-providers/21.1.1.rsp/keycloak-russian-providers-21.1.1.rsp.jar \
  /opt/keycloak/providers/
ADD --checksum=sha256:de82f0e4602eea0187df36779ae8cfc1653b6d920125674af4d365d0bca59508 --chmod=644 \
  https://repo1.maven.org/maven2/com/jayway/jsonpath/json-path/2.7.0/json-path-2.7.0.jar \
  /opt/keycloak/providers/
ADD --checksum=sha256:28c17ed16ac22e6845743fd1e84321edf5d7735fc216e44ee269d106bf3d8146 --chmod=644 \
  https://repo1.maven.org/maven2/net/minidev/json-smart/2.4.7/json-smart-2.4.7.jar \
  /opt/keycloak/providers/
