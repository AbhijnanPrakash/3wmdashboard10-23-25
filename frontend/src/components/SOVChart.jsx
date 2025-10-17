import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, Cell } from 'recharts'

export default function SOVChart({ data }) {
  if (!data || !data.brands) {
    return (
      <div className="card">
        <p className="text-gray-400">No Share-of-Voice data available</p>
      </div>
    )
  }

  // Convert to chart data format
  const chartData = Object.entries(data.brands).map(([brand, info]) => ({
    brand,
    share: info.share_pct,
    mentions: info.count,
    isClient: info.is_client
  }))

  // Sort by share descending
  chartData.sort((a, b) => b.share - a.share)

  // Take top 5
  const topBrands = chartData.slice(0, 5)

  return (
    <div className="card">
      <div className="mb-4">
        <h3 className="text-xl font-semibold mb-2">Top 5 Brands by Mention Share</h3>
        <p className="text-sm text-gray-400">
          {data.total_mentions} total mentions across {data.engines === 'all' ? 'all engines' : data.engines}
        </p>
      </div>

      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={topBrands}>
          <XAxis dataKey="brand" stroke="#6b7280" />
          <YAxis stroke="#6b7280" />
          <Tooltip 
            contentStyle={{ backgroundColor: '#1f2937', border: '1px solid #374151' }}
            labelStyle={{ color: '#fff' }}
          />
          <Bar dataKey="share" fill="#00BFFF" radius={[8, 8, 0, 0]}>
            {topBrands.map((entry, index) => (
              <Cell key={index} fill={entry.isClient ? '#00FF9F' : '#00BFFF'} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      <div className="mt-4 grid grid-cols-5 gap-2">
        {topBrands.map((brand, idx) => (
          <div key={idx} className="text-center">
            <div className={`text-sm font-semibold ${brand.isClient ? 'text-3wm-green' : 'text-gray-300'}`}>
              {brand.share.toFixed(1)}%
            </div>
            <div className="text-xs text-gray-500">{brand.mentions} mentions</div>
          </div>
        ))}
      </div>
    </div>
  )
}
