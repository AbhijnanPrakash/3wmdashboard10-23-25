import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'

export default function SentimentCard({ trends }) {
  if (!trends || !trends.sentiment) {
    return (
      <div className="card">
        <p className="text-gray-400">No sentiment data available</p>
      </div>
    )
  }

  const { sentiment } = trends
  const getSentimentColor = (score) => {
    if (score >= 0.3) return 'text-green-400'
    if (score <= -0.3) return 'text-red-400'
    return 'text-yellow-400'
  }

  const getSentimentBg = (score) => {
    if (score >= 0.3) return 'bg-green-500/20'
    if (score <= -0.3) return 'bg-red-500/20'
    return 'bg-yellow-500/20'
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
      <div className={`metric-card ${getSentimentBg(sentiment.last_week)}`}>
        <div className="text-sm text-gray-400 mb-2">Current Sentiment</div>
        <div className={`text-4xl font-bold ${getSentimentColor(sentiment.last_week)}`}>
          {sentiment.last_week >= 0 ? '+' : ''}{sentiment.last_week.toFixed(2)}
        </div>
        <div className="text-xs text-gray-500 mt-2">{sentiment.client_brand}</div>
      </div>

      <div className="metric-card">
        <div className="text-sm text-gray-400 mb-2">Week-over-Week Change</div>
        <div className={`text-4xl font-bold ${sentiment.delta >= 0 ? 'text-green-400' : 'text-red-400'}`}>
          {sentiment.delta >= 0 ? '+' : ''}{sentiment.delta.toFixed(2)}
        </div>
        <div className="text-xs text-gray-500 mt-2">
          {sentiment.delta_pct >= 0 ? '+' : ''}{sentiment.delta_pct}% change
        </div>
      </div>

      <div className="metric-card">
        <div className="text-sm text-gray-400 mb-2">Previous Week</div>
        <div className="text-4xl font-bold text-gray-500">
          {sentiment.prev_week >= 0 ? '+' : ''}{sentiment.prev_week.toFixed(2)}
        </div>
        <div className="text-xs text-gray-500 mt-2">Baseline comparison</div>
      </div>
    </div>
  )
}
