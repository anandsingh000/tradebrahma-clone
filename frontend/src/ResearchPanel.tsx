import { useEffect, useState, type FormEvent } from 'react';
import { createNote, getNotes, getSnapshots, type ResearchNote, type SnapshotSummary } from './api';

export default function ResearchPanel() {
  const [snapshots, setSnapshots] = useState<SnapshotSummary[]>([]);
  const [notes, setNotes] = useState<ResearchNote[]>([]);
  const [title, setTitle] = useState('');
  const [symbol, setSymbol] = useState('');
  const [body, setBody] = useState('');
  const [snapshotId, setSnapshotId] = useState('');
  const [message, setMessage] = useState('Notes are local, timestamped, and linked to source snapshots.');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { Promise.all([getSnapshots(), getNotes()]).then(([snapshotResponse, noteResponse]) => { setSnapshots(snapshotResponse.snapshots); setNotes(noteResponse.notes); setSnapshotId(snapshotResponse.snapshots[0]?.snapshotId ?? ''); }).catch(cause => setError(cause instanceof Error ? cause.message : 'Could not load research workspace.')); }, []);
  const save = async (event: FormEvent) => {
    event.preventDefault(); setError(null);
    try {
      const response = await createNote({ title, symbol, body, snapshotId: snapshotId || undefined });
      setNotes(current => [response.note, ...current]); setTitle(''); setBody(''); setMessage('Research note saved with provenance link.');
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not save research note.'); }
  };
  return <div className="lab-panel">
    <div className="lab-banner"><div><strong>RESEARCH BOOK · SOURCE-FIRST</strong><p>Write observations beside the data snapshot that informed them.</p></div><span className="badge">LOCAL NOTES</span></div>
    {error && <p className="lab-error" role="alert">{error}</p>}<p className="lab-notice" role="status">{message}</p>
    <form className="research-form" onSubmit={save}><label>Title<input required maxLength={120} value={title} onChange={event => setTitle(event.target.value)} placeholder="e.g. Bank Nifty put build-up" /></label><label>Symbol<input maxLength={40} value={symbol} onChange={event => setSymbol(event.target.value.toUpperCase())} placeholder="NIFTY / RELIANCE" /></label><label>Source snapshot<select value={snapshotId} onChange={event => setSnapshotId(event.target.value)}><option value="">No linked snapshot</option>{snapshots.map(item => <option key={item.snapshotId} value={item.snapshotId}>{item.symbol ?? 'Unknown'} · {item.sourceName} · {item.snapshotId.slice(0, 8)}</option>)}</select></label><label className="research-body">Observation<textarea required maxLength={10000} rows={5} value={body} onChange={event => setBody(event.target.value)} placeholder="Record thesis, invalidation, assumptions, and what the source does not tell you." /></label><button type="submit">Save research note</button></form>
    <div className="lab-notes">{notes.length ? notes.map(note => <article className="note-card" key={note.id}><div className="note-meta"><strong>{note.title}</strong><span>{note.symbol ?? 'GENERAL'} · {new Date(note.createdAt).toLocaleString('en-IN')}</span></div><p>{note.body}</p><small>{note.snapshotId ? `Snapshot ${note.snapshotId.slice(0, 10)}…` : 'No snapshot linked'}</small></article>) : <div className="empty"><strong>No research notes yet</strong><p>Link a note to a snapshot so an AI/MCP client can return evidence instead of unsupported conclusions.</p></div>}</div>
  </div>;
}
