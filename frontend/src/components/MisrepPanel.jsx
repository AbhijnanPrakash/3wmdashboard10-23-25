import { useState, useEffect } from 'react'

export default function MisrepPanel() {
  const [misreps, setMisreps] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // Fetch misrepresentation flags from alerts
    fetch('/api/alerts')
      .then(res => res.json())
      .then(data => {
        const misrepAlerts = data.filter(a => a.type === 'misrep')
        setMisreps(misrepAlerts)
      })
      .catch(err => console.error('Failed to fetch misreps:', err))
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return <div className="card text-gray-400">Loading...</div>
  }

  if (misreps.length === 0) {
    return (
      <div className="card">
        <p className="text-green-400">✓ No misrepresentation flags found</p>
      </div>
    )
  }

  return (
    <div className="card">
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b border-gray-800">
              <th className="text-left py-3 px-4 text-sm font-semibold">Brand</th>
              <th className="text-left py-3 px-4 text-sm font-semibold">Issue</th>
              <th className="text-left py-3 px-4 text-sm font-semibold">Answer ID</th>
              <th className="text-left py-3 px-4 text-sm font-semibold">Date</th>
            </tr>
          </thead>
          <tbody>
            {misreps.map((alert) => (
              <tr key={alert.id} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                <td className="py-3 px-4 text-sm">{alert.payload.brand}</td>
                <td className="py-3 px-4 text-sm text-red-400">{alert.payload.notes}</td>
                <td className="py-3 px-4 text-sm">
                  <a 
                    href={`#answer-${alert.payload.answer_id}`}
                    className="text-3wm-blue hover:underline"
                  >
                    #{alert.payload.answer_id}
                  </a>
                </td>
                <td className="py-3 px-4 text-sm text-gray-500">
                  {new Date(alert.created_at).toLocaleDateString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
