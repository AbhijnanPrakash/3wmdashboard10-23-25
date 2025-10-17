import { useState, useEffect } from 'react'
import SentimentCard from './components/SentimentCard'
import SOVChart from './components/SOVChart'
import HeatmapView from './components/HeatmapView'
import AlertsList from './components/AlertsList'
import MisrepPanel from './components/MisrepPanel'

function App() {
  const [sov, setSov] = useState(null)
  const [trends, setTrends] = useState(null)
  const [alerts, setAlerts] = useState([])
  const [topics, setTopics] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [sovRes, trendsRes, alertsRes, topicsRes] = await Promise.all([
          fetch('/api/sov?window=30d'),
          fetch('/api/trends'),
          fetch('/api/alerts'),
          fetch('/api/topics')
        ])
        
        setSov(await sovRes.json())
        setTrends(await trendsRes.json())
        setAlerts(await alertsRes.json())
        setTopics(await topicsRes.json())
      } catch (err) {
        console.error('Failed to fetch data:', err)
      } finally {
        setLoading(false)
      }
    }
    
    fetchData()
  }, [])

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-2xl gradient-text">Loading Intelligence Dashboard...</div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-950 via-gray-900 to-gray-950">
      {/* Header */}
      <header className="border-b border-gray-800 bg-gray-900/50 backdrop-blur-lg sticky top-0 z-50">
        <div className="container mx-auto px-6 py-4">
          <h1 className="text-3xl font-bold gradient-text">GAAR™ Intelligence Platform</h1>
          <p className="text-gray-400 mt-1">AI Search Visibility & Competitor Analytics</p>
        </div>
      </header>

      <div className="container mx-auto px-6 py-8 space-y-8">
        {/* Sentiment & Trends */}
        <section>
          <h2 className="text-2xl font-bold mb-4">Sentiment Analysis</h2>
          <SentimentCard trends={trends} />
        </section>

        {/* Share of Voice */}
        <section>
          <h2 className="text-2xl font-bold mb-4">Share-of-Voice</h2>
          <SOVChart data={sov} />
        </section>

        {/* Topic Heatmap */}
        <section>
          <h2 className="text-2xl font-bold mb-4">Topic Coverage Heatmap</h2>
          <HeatmapView data={topics} />
        </section>

        {/* Alerts */}
        <section>
          <h2 className="text-2xl font-bold mb-4">Alerts & Monitoring</h2>
          <AlertsList alerts={alerts} />
        </section>

        {/* Misrepresentation */}
        <section>
          <h2 className="text-2xl font-bold mb-4">Misrepresentation Flags</h2>
          <MisrepPanel />
        </section>
      </div>
    </div>
  )
}

export default App
