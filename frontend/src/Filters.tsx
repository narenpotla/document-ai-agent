import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  SlidersHorizontal,
  X,
  FileSpreadsheet,
  LoaderCircle,
} from 'lucide-react'
import { api, localDate } from './patients'

export type Criteria = Record<string, string>
export function Filters({
  canExport,
  values,
  apply,
  term,
  count,
  ready,
}: {
  canExport: boolean
  values: Criteria
  apply: (values: Criteria) => void
  term: string
  count: number
  ready: boolean
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [draft, setDraft] = useState<Criteria>({})
  const [single, setSingle] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [error, setError] = useState('')
  const set = (key: string, value: string) =>
    setDraft({ ...draft, [key]: value })
  function field(
    key: string,
    title: string,
    type = 'text',
    min?: number | string,
  ) {
    return (
      <label>
        {title}
        <input
          type={type}
          value={draft[key] || ''}
          onChange={(e) => set(key, e.target.value)}
          maxLength={150}
          min={min}
          max={type === 'number' ? 150 : undefined}
        />
      </label>
    )
  }
  function submit(e: FormEvent) {
    e.preventDefault()
    const next = { ...draft }
    if (single) next.registered_to = next.registered_from
    apply(
      Object.fromEntries(
        Object.entries(next)
          .filter(([, v]) => v?.trim())
          .map(([k, v]) => [k, v.trim()]),
      ),
    )
    dialog.current?.close()
  }
  async function download() {
    setExporting(true)
    setError('')
    try {
      const { data } = await api.get<Blob>('/patients/export', {
        params: { ...values, search: term.trim() },
        responseType: 'blob',
        timeout: 180000,
      })
      if (!data.type.includes('spreadsheetml')) throw Error()
      const url = URL.createObjectURL(data)
      const a = document.createElement('a')
      a.href = url
      a.download = 'patients-' + localDate() + '.xlsx'
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 30000)
    } catch {
      setError('Export failed. Try again or narrow the filters.')
    } finally {
      setExporting(false)
    }
  }
  const active = [
    { keys: ['registered_from', 'registered_to'], label: 'Registered' },
    { keys: ['city'], label: 'City' },
    { keys: ['sex'], label: 'Sex' },
    { keys: ['min_age', 'max_age'], label: 'Age' },
  ].filter((group) => group.keys.some((key) => values[key]))
  function describe(keys: string[]) {
    const [from, to] = keys.map((key) => values[key])
    if (keys.length === 1 || from === to) return from
    if (from && to) return from + ' – ' + to
    return from ? 'from ' + from : 'up to ' + to
  }
  return (
    <>
      <div className="filterTools">
        <button
          onClick={() => {
            setDraft(values)
            setSingle(
              !!values.registered_from &&
                values.registered_from === values.registered_to,
            )
            dialog.current?.showModal()
          }}
        >
          <SlidersHorizontal />
          Filters{active.length ? ' (' + active.length + ')' : ''}
        </button>
        {canExport && (
          <button
            disabled={exporting || !ready || !count}
            onClick={download}
            title="Export all matching patients, including IDs and contact details"
          >
            {exporting ? (
              <LoaderCircle className="spin" />
            ) : (
              <FileSpreadsheet />
            )}
            Export Excel
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {!!active.length && (
        <div className="chips">
          {active.map(({ keys, label }) => (
            <button
              key={label}
              onClick={() => {
                const next = { ...values }
                for (const key of keys) delete next[key]
                apply(next)
              }}
            >
              {label} · {describe(keys)}
              <X />
            </button>
          ))}
          <button onClick={() => apply({})}>Clear filters</button>
        </div>
      )}
      <dialog ref={dialog} aria-labelledby="filterTitle">
        <form onSubmit={submit} autoComplete="off">
          <div className="filterHead">
            <h2 id="filterTitle">
              <SlidersHorizontal />
              Filter patients
            </h2>
            <button
              type="button"
              aria-label="Close filters"
              onClick={() => dialog.current?.close()}
            >
              <X />
            </button>
          </div>
          <div className="filterBody">
            <div className="dateMode">
              <strong>Registration date</strong>
              <div role="group" aria-label="Registration date mode">
                <button
                  type="button"
                  aria-pressed={single}
                  onClick={() => setSingle(true)}
                >
                  Single date
                </button>
                <button
                  type="button"
                  aria-pressed={!single}
                  onClick={() => setSingle(false)}
                >
                  Date range
                </button>
              </div>
            </div>
            <div className="criteria">
              {field('registered_from', single ? 'Date' : 'From', 'date')}
              {!single &&
                field(
                  'registered_to',
                  'Through',
                  'date',
                  draft.registered_from,
                )}
            </div>
            <div className="criteria demographics">
              {field('city', 'City')}
              <label>
                Sex / Gender
                <select
                  value={draft.sex || ''}
                  onChange={(e) => set('sex', e.target.value)}
                >
                  <option value="">All</option>
                  <option>Female</option>
                  <option>Male</option>
                  <option>Other</option>
                </select>
              </label>
              {field('min_age', 'Min age', 'number', 0)}
              {field('max_age', 'Max age', 'number', draft.min_age || 0)}
            </div>
          </div>
          <footer>
            <button
              type="button"
              onClick={() => {
                setDraft({})
                setSingle(false)
              }}
            >
              Reset
            </button>
            <button className="primary">Apply filters</button>
          </footer>
        </form>
      </dialog>
    </>
  )
}
