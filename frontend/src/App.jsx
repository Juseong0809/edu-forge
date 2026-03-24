import { Routes, Route } from 'react-router-dom'
import Upload from './pages/Upload'
import Preview from './pages/Preview'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Upload />} />
      <Route path="/preview/:jobId" element={<Preview />} />
    </Routes>
  )
}
