export default function HeatmapView({ data }) {
  if (!data || !data.heatmap) {
    return (
      <div className="card">
        <p className="text-gray-400">No topic coverage data available</p>
      </div>
    )
  }

  const getColorByFreshness = (days) => {
    if (days <= 1) return 'bg-green-500/30 border-green-500'
    if (days <= 7) return 'bg-yellow-500/30 border-yellow-500'
    if (days <= 30) return 'bg-orange-500/30 border-orange-500'
    return 'bg-red-500/30 border-red-500'
  }

  const getFreshness Text = (days) => {
    if (days === 999) return 'Never'
    if (days === 0) return 'Today'
    if (days === 1) return 'Yesterday'
    return `${days}d ago`
  }

  return (
    <div className="card">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {data.heatmap.map((item) => (
          <div 
            key={item.prompt_id}
            className={`p-4 rounded-lg border ${getColorByFreshness(item.freshness_days)} transition-all hover:scale-105`}
          >
            <div className="flex justify-between items-start mb-2">
              <h4 className="font-semibold text-sm">{item.topic}</h4>
              <span className="px-2 py-1 rounded text-xs bg-gray-800">
                Priority {item.priority}
              </span>
            </div>
            
            <div className="text-xs text-gray-400 space-y-1">
              <div>Recent answers: {item.recent_answers}</div>
              <div>Last seen: {getFreshnessText(item.freshness_days)}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
