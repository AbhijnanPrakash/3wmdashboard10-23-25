export default function AlertsList({ alerts }) {
  if (!alerts || alerts.length === 0) {
    return (
      <div className="card">
        <p className="text-green-400">✓ No active alerts</p>
      </div>
    )
  }

  const getAlertIcon = (type) => {
    switch (type) {
      case 'sov_drop': return '📉'
      case 'sentiment_dip': return '😟'
      case 'visibility_gap': return '👁️'
      case 'misrep': return '⚠️'
      default: return '🔔'
    }
  }

  const getAlertColor = (type) => {
    switch (type) {
      case 'sov_drop': return 'border-red-500'
      case 'sentiment_dip': return 'border-orange-500'
      case 'visibility_gap': return 'border-yellow-500'
      case 'misrep': return 'border-red-600'
      default: return 'border-gray-500'
    }
  }

  return (
    <div className="card space-y-3">
      {alerts.map((alert) => (
        <div 
          key={alert.id} 
          className={`p-4 rounded-lg border-l-4 bg-gray-800/50 ${getAlertColor(alert.type)}`}
        >
          <div className="flex items-start gap-3">
            <span className="text-2xl">{getAlertIcon(alert.type)}</span>
            <div className="flex-1">
              <div className="font-semibold capitalize">
                {alert.type.replace('_', ' ')}
              </div>
              <div className="text-sm text-gray-400 mt-1">
                {JSON.stringify(alert.payload, null, 2)}
              </div>
              <div className="text-xs text-gray-500 mt-2">
                {new Date(alert.created_at).toLocaleString()}
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}
