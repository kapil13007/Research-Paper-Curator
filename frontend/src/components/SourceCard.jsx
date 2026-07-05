export default function SourceCard({ index, source }) {
  return (
    <a
      className="source-card"
      href={source.arxiv_url || '#'}
      target="_blank"
      rel="noreferrer"
    >
      <span className="source-index">[{index}]</span>
      <div>
        <div className="source-title">{source.title}</div>
        <div className="source-meta">
          {source.authors?.slice(0, 3).join(', ')}
          {source.authors?.length > 3 ? ' et al.' : ''}
          {source.published ? ` · ${source.published.slice(0, 10)}` : ''}
        </div>
        <div className="source-snippet">{source.chunk_text?.slice(0, 160)}…</div>
      </div>
    </a>
  )
}
