import React, { useEffect, useState } from 'react';

const API_URL = process.env.REACT_APP_API_URL;

type ReportDay = {
  report_date: string;
  prosthesis_id: number;
  model: string;
  serial_number: string;
  full_name: string;
  movements: number;
  avg_reaction_ms: number;
  max_reaction_ms: number;
  errors: number;
  avg_battery_pct: number;
};

type Report = {
  username: string;
  date_from: string;
  date_to: string;
  processed_until: string | null;
  days: ReportDay[];
};

const ReportPage: React.FC = () => {
  const [initialized, setInitialized] = useState(false);
  const [authenticated, setAuthenticated] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<Report | null>(null);

  useEffect(() => {
    fetch(`${API_URL}/auth/me`, { credentials: 'include' })
      .then((response) => setAuthenticated(response.ok))
      .catch(() => setAuthenticated(false))
      .finally(() => setInitialized(true));
  }, []);

  const logout = async () => {
    await fetch(`${API_URL}/auth/logout`, { method: 'POST', credentials: 'include' });
    setAuthenticated(false);
  };

  const getReport = async () => {
    try {
      setLoading(true);
      setError(null);
      setReport(null);

      const response = await fetch(`${API_URL}/api/reports`, {
        credentials: 'include'
      });

      if (response.status === 401) {
        setAuthenticated(false);
        return;
      }
      const body = await response.json();
      if (!response.ok) {
        setError(body.error || `Request failed with status ${response.status}`);
        return;
      }

      // the API returns a CDN link to the report file
      const file = await fetch(body.url);
      if (!file.ok) {
        setError(`Report download failed with status ${file.status}`);
        return;
      }
      setReport(await file.json());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  if (!initialized) {
    return <div>Loading...</div>;
  }

  if (!authenticated) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-gray-100">
        <button
          onClick={() => window.location.assign(`${API_URL}/auth/login`)}
          className="px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600"
        >
          Login
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-gray-100">
      <div className="p-8 bg-white rounded-lg shadow-md">
        <h1 className="text-2xl font-bold mb-6">Usage Reports</h1>
        
        <button
          onClick={getReport}
          disabled={loading}
          className={`px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 ${
            loading ? 'opacity-50 cursor-not-allowed' : ''
          }`}
        >
          {loading ? 'Generating Report...' : 'Get Report'}
        </button>

        <button
          onClick={logout}
          className="ml-2 px-4 py-2 bg-gray-200 text-gray-700 rounded hover:bg-gray-300"
        >
          Logout
        </button>

        {error && (
          <div className="mt-4 p-4 bg-red-100 text-red-700 rounded">
            {error}
          </div>
        )}

        {report && (
          <div className="mt-6">
            <p className="text-sm text-gray-600">
              Period: {report.date_from} to {report.date_to}. Data processed up
              to {report.processed_until ?? 'no date yet'}.
            </p>
            {report.days.length === 0 ? (
              <p className="mt-4 text-gray-700">No processed data for this period</p>
            ) : (
              <table className="mt-4 text-sm border-collapse">
                <thead>
                  <tr className="bg-gray-100">
                    <th className="px-3 py-2 text-left">Date</th>
                    <th className="px-3 py-2 text-left">Prosthesis</th>
                    <th className="px-3 py-2 text-right">Movements</th>
                    <th className="px-3 py-2 text-right">Avg reaction, ms</th>
                    <th className="px-3 py-2 text-right">Max reaction, ms</th>
                    <th className="px-3 py-2 text-right">Errors</th>
                    <th className="px-3 py-2 text-right">Avg battery, %</th>
                  </tr>
                </thead>
                <tbody>
                  {report.days.map((day) => (
                    <tr key={`${day.report_date}-${day.prosthesis_id}`} className="border-t">
                      <td className="px-3 py-2">{day.report_date}</td>
                      <td className="px-3 py-2">{day.model} ({day.serial_number})</td>
                      <td className="px-3 py-2 text-right">{day.movements}</td>
                      <td className="px-3 py-2 text-right">{day.avg_reaction_ms.toFixed(1)}</td>
                      <td className="px-3 py-2 text-right">{day.max_reaction_ms}</td>
                      <td className="px-3 py-2 text-right">{day.errors}</td>
                      <td className="px-3 py-2 text-right">{day.avg_battery_pct.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default ReportPage;