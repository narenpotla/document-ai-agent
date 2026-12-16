import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  CheckCircle2,
  ChevronRight,
  CircleAlert,
  ClipboardList,
  CloudUpload,
  ContactRound,
  LoaderCircle,
  MapPin,
  Plus,
  RotateCcw,
  Save,
  Search,
  Sparkles,
  UserRound,
  UserRoundPlus,
  X,
} from 'lucide-react'
import {
  addressFields,
  addressKeys,
  ageFrom,
  api,
  blank,
  localDate,
  message,
  payload,
  toForm,
} from './patients'
import type { DocumentData, Form, Patient, Summary } from './patients'

import { Filters, type Criteria } from './Filters'

function Directory({
  canExport,
  active,
  refresh,
  busy,
  open,
}: {
  canExport: boolean
  active?: number
  refresh: number
  busy: boolean
  open: (id: number) => void
}) {
  const [term, search] = useState('')
  const [filters, setFilters] = useState<Criteria>({})
  const [page, setPage] = useState(1)
  const [count, setCount] = useState(0)
  const filtered = !!term.trim() || !!Object.keys(filters).length
  function updateSearch(value: string, next = filters) {
    setStatus('loading')
    setPage(1)
    search(value)
    setFilters(next)
  }
  const [items, setItems] = useState<Summary[]>([])
  const [status, setStatus] = useState('loading')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    const signal = controller.signal
    const timer = setTimeout(
      async () => {
        setStatus('loading')
        try {
          const { data, headers } = await api.get<Summary[]>('/patients', {
            params: { ...filters, search: term.trim(), page },
            signal,
          })
          if (!signal.aborted) {
            setItems(data)
            setCount(Number(headers['x-total-count'] ?? data.length))
            setStatus('ready')
          }
        } catch {
          if (!signal.aborted) setStatus('failed')
        }
      },
      term ? 250 : 0,
    )
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [term, refresh, retry, filters, page])
  return (
    <aside>
      <h2>
        <Search />
        Patient search
      </h2>
      <div className="search">
        <Search size={18} />
        <input
          aria-label="Search patients"
          placeholder="Name, phone or ID number"
          maxLength={150}
          value={term}
          onChange={(e) => {
            updateSearch(e.target.value)
          }}
        />
        {term && (
          <button aria-label="Clear search" onClick={() => updateSearch('')}>
            <X size={16} />
          </button>
        )}
      </div>
      <Filters
        canExport={canExport}
        term={term}
        values={filters}
        apply={(next) => updateSearch(term, next)}
        count={count}
        ready={status === 'ready'}
      />
      <div className="listTitle">
        {filtered ? 'Search results' : 'Recent patients'}{' '}
        {status === 'ready' && <span>{count}</span>}
      </div>
      <div className="records" aria-live="polite">
        {status === 'loading' ? (
          <p>Loading patients…</p>
        ) : status === 'failed' ? (
          <div className="empty">
            <CircleAlert />
            <b>Cannot load patients</b>
            <button onClick={() => setRetry(retry + 1)}>Try again</button>
          </div>
        ) : items.length ? (
          items.map((p) => (
            <button
              className={'person ' + (p.id === active ? 'active' : '')}
              key={p.id}
              disabled={busy}
              onClick={() => open(p.id)}
            >
              <span className="avatar">
                {p.name
                  .split(/\s+/)
                  .slice(0, 2)
                  .map((s) => s[0])
                  .join('')
                  .toUpperCase()}
              </span>
              <span>
                <b>{p.name}</b>
                <small>
                  {[
                    p.patient_number,
                    p.sex,
                    p.age != null ? p.age + ' yrs' : '',
                  ]
                    .filter(Boolean)
                    .join(' · ')}
                </small>
              </span>
              <ChevronRight size={17} />
            </button>
          ))
        ) : (
          <div className="empty">
            <div className="paper">
              <ClipboardList size={38} />
              <Search size={25} />
            </div>
            <b>{filtered ? 'No matches found' : 'No recent patients'}</b>
            <p>
              {filtered
                ? 'Try a different search or clear a filter.'
                : 'New registrations will appear here.'}
            </p>
          </div>
        )}
      </div>
      {count > 30 && (
        <nav className="paging" aria-label="Search results pages">
          <button
            disabled={page === 1 || status !== 'ready'}
            onClick={() => setPage(page - 1)}
          >
            Previous
          </button>
          <span>
            {page} / {Math.ceil(count / 30)}
          </span>
          <button
            disabled={page * 30 >= count || status !== 'ready'}
            onClick={() => setPage(page + 1)}
          >
            Next
          </button>
        </nav>
      )}
    </aside>
  )
}

export default function App() {
  const [permissions, setPermissions] = useState({
    export: false,
    extract: false,
  })
  useEffect(() => {
    const controller = new AbortController()
    api
      .get('/capabilities', { signal: controller.signal })
      .then(({ data }) => setPermissions(data))
      .catch(() => {
        /* Restricted features stay hidden when access is unknown. */
      })
    return () => controller.abort()
  }, [])
  const [form, setForm] = useState({ ...blank })
  const [current, select] = useState<Patient>()
  const [busy, working] = useState('')
  const [notice, notify] = useState({ text: '', error: false })
  const [refresh, reload] = useState(0)
  const [pages, setPages] = useState<DocumentData[]>([])
  const [page, setPage] = useState(0)
  const [dirty, mark] = useState(false)
  const [files, setFiles] = useState<File[]>([])
  const picker = useRef<HTMLInputElement>(null)
  const card = useRef<HTMLElement>(null)
  const alert = (text = '', error = false) => notify({ text, error })
  useEffect(() => {
    if (notice.text)
      card.current
        ?.querySelector('[role="alert"]')
        ?.scrollIntoView({ block: 'nearest' })
  }, [notice])
  const discard = () => !dirty || window.confirm('Discard unsaved changes?')
  function replace(patient?: Patient) {
    select(patient)
    setForm(patient ? toForm(patient) : { ...blank })
    setFiles([])
    setPages([])
    setPage(0)
    mark(false)
    alert()
  }
  function change(key: keyof Form, value: string) {
    setForm({
      ...form,
      [key]: value,
      ...(key === 'date_of_birth' ? { age: ageFrom(value) } : {}),
    })
    mark(true)
    alert()
  }
  async function open(id: number) {
    if (!discard()) return
    working('opening')
    try {
      replace((await api.get<Patient>('/patients/' + id)).data)
      card.current?.scrollIntoView({ block: 'nearest' })
    } catch (err) {
      alert(message(err), true)
    } finally {
      working('')
    }
  }
  function applyPage(data: DocumentData, index: number) {
    setForm(toForm(data))
    setPage(index)
    mark(true)
    alert('Document read. Verify the details before registering.')
  }
  function addFiles(selected: File[]) {
    const next = [...files, ...selected]
    if (next.length > 3)
      return alert('Choose up to three images for one patient.', true)
    if (next.some((f) => !/\.(png|jpe?g|pdf)$/i.test(f.name)))
      return alert('Choose PNG, JPG, JPEG or PDF files.', true)
    if (next.length > 1 && next.some((f) => /\.pdf$/i.test(f.name)))
      return alert('Choose a PDF separately from images.', true)
    if (next.some((f) => !f.size || f.size > 10 * 1024 * 1024))
      return alert('Each file must be nonempty and up to 10 MB.', true)
    setFiles(next)
    alert()
  }
  async function upload() {
    if (
      dirty &&
      !window.confirm('Replace this form with the extracted details?')
    )
      return
    const body = new FormData()
    files.forEach((file) => body.append('file', file))
    working('uploading')
    alert()
    try {
      const { data } = await api.post<DocumentData | { pages: DocumentData[] }>(
        '/extract',
        body,
        { timeout: 360000 },
      )
      const docs = 'pages' in data ? data.pages : [data]
      setPages(docs)
      applyPage(docs[0], 0)
      if (files.length > 1)
        alert(
          'Combined ' +
            files.length +
            ' images. Check the details and any blank fields before registering.',
        )
      setFiles([])
    } catch (err) {
      alert(message(err), true)
    } finally {
      working('')
    }
  }
  async function save(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    if (
      files.length &&
      !window.confirm('Register without extracting the selected files?')
    )
      return
    if (!form.name.trim()) return alert('Enter a patient name.', true)
    working('saving')
    alert()
    try {
      const { data } = current
        ? await api.put<Patient>('/patients/' + current.id, payload(form), {
            headers: { 'X-Record-Version': current.updated_at },
          })
        : await api.post<Patient>('/patients', payload(form))
      replace(data)
      reload(refresh + 1)
      alert(
        data.patient_number +
          (current ? ' updated.' : ' registered successfully.'),
      )
    } catch (err) {
      alert(message(err), true)
    } finally {
      working('')
    }
  }
  function field(key: keyof Form, label: string, placeholder = '', span = 2) {
    const type =
      key === 'date_of_birth'
        ? 'date'
        : key === 'age'
          ? 'number'
          : key === 'phone_number'
            ? 'tel'
            : 'text'
    return (
      <label key={key} className={'col' + span}>
        <span>
          {label}
          {key === 'name' && <em> *</em>}
        </span>
        <input
          value={form[key]}
          onChange={(e) => change(key, e.target.value)}
          type={type}
          placeholder={placeholder}
          required={key === 'name'}
          readOnly={key === 'age' && !!form.date_of_birth}
          maxLength={
            key === 'phone_number' ? 32 : key === 'id_number' ? 80 : 150
          }
          min={key === 'age' ? 0 : undefined}
          max={
            key === 'age'
              ? 150
              : key === 'date_of_birth'
                ? localDate()
                : undefined
          }
        />
      </label>
    )
  }
  return (
    <>
      <header>
        <div className="bar">
          <strong>
            <i>
              <Plus size={28} strokeWidth={4.8} />
            </i>
            Happy Hospitals
          </strong>
          <span className="title">Patient Registration</span>
          <span className="desk">
            <UserRound size={18} /> Reception Desk
          </span>
        </div>
      </header>
      <main>
        <Directory
          canExport={permissions.export}
          active={current?.id}
          refresh={refresh}
          busy={!!busy}
          open={open}
        />
        <section ref={card}>
          <div className="heading">
            <h1>
              {current ? <ContactRound /> : <UserRoundPlus />}
              {current ? current.patient_number : 'New patient registration'}
            </h1>
            {current && (
              <button disabled={!!busy} onClick={() => discard() && replace()}>
                <Plus size={17} />
                New patient
              </button>
            )}
          </div>
          {current && (
            <div className="identity">
              UUID · {current.patient_uuid}{' '}
              <span>
                Registered{' '}
                {new Date(current.created_at).toLocaleDateString('en-IN', {
                  timeZone: 'Asia/Kolkata',
                })}
              </span>
            </div>
          )}
          <form onSubmit={save} autoComplete="off">
            <fieldset disabled={!!busy}>
              {!current && permissions.extract && (
                <div className="upload">
                  <div className="art">
                    <ContactRound />
                    <Sparkles />
                  </div>
                  <div>
                    <b>Autofill from ID</b>
                    <small>
                      1–3 PNG or JPEG images for one patient, or 1 PDF
                    </small>
                    <small>
                      10 MB each · Sent to OpenRouter for extraction
                    </small>
                  </div>
                  <input
                    type="file"
                    multiple
                    hidden
                    ref={picker}
                    accept=".png,.jpg,.jpeg,.pdf"
                    onChange={(e) => {
                      const selected = Array.from(e.target.files ?? [])
                      e.target.value = ''
                      if (selected.length) addFiles(selected)
                    }}
                  />
                  {files.length === 0 ? (
                    <button
                      type="button"
                      onClick={() => picker.current?.click()}
                    >
                      <CloudUpload />
                      Choose files
                    </button>
                  ) : (
                    <button type="button" onClick={upload}>
                      {busy === 'uploading' ? (
                        <>
                          <LoaderCircle className="spin" />
                          Extracting…
                        </>
                      ) : (
                        <>
                          <Sparkles />
                          Extract details
                        </>
                      )}
                    </button>
                  )}
                </div>
              )}
              {files.length > 0 && (
                <div className="selectedFiles">
                  {files.map((file, index) => (
                    <button
                      type="button"
                      key={index}
                      aria-label={'Remove ' + file.name}
                      onClick={() => {
                        setFiles(files.filter((_, i) => i !== index))
                        alert()
                      }}
                    >
                      <span>{file.name}</span>
                      <X />
                    </button>
                  ))}
                  {files.length < 3 && !/\.pdf$/i.test(files[0].name) && (
                    <button
                      type="button"
                      onClick={() => picker.current?.click()}
                    >
                      <Plus /> Add image
                    </button>
                  )}
                </div>
              )}
              {pages.length > 1 && (
                <label className="page">
                  Select the patient’s PDF page
                  <select
                    value={page}
                    onChange={(e) => {
                      const index = Number(e.target.value)
                      if (discard()) applyPage(pages[index], index)
                    }}
                  >
                    {pages.map((p, i) => (
                      <option key={i} value={i}>
                        Page {i + 1} {p.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {notice.text && (
                <div
                  role="alert"
                  className={notice.error ? 'error' : 'success'}
                >
                  {notice.error ? <CircleAlert /> : <CheckCircle2 />}
                  {notice.text}
                </div>
              )}
              <h3>
                <UserRound />
                Patient information
              </h3>
              <div className="grid">
                {field('name', 'Full name', 'Enter full name', 3)}
                {field('id_number', 'ID number', 'Enter ID number', 3)}
                <label>
                  Sex
                  <select
                    value={form.sex}
                    onChange={(e) => change('sex', e.target.value)}
                  >
                    <option value="">Select sex</option>
                    {[...new Set(['Female', 'Male', 'Other', form.sex])]
                      .filter(Boolean)
                      .map((s) => (
                        <option key={s}>{s}</option>
                      ))}
                  </select>
                </label>
                {field('date_of_birth', 'Date of birth')}
                {field('age', 'Age', 'Years')}
                {field('phone_number', 'Phone number', 'Enter phone number', 3)}
              </div>
              <h3>
                <MapPin />
                Address information
              </h3>
              <div className="grid">
                {addressKeys.map((k) =>
                  field(
                    k,
                    addressFields[k],
                    k === 'full_address' ? 'Enter full address' : '',
                    k === 'full_address' ? 6 : 2,
                  ),
                )}
              </div>
              <footer>
                <button
                  type="button"
                  onClick={() => discard() && replace(current)}
                >
                  <RotateCcw />
                  {current ? 'Reset' : 'Clear'}
                </button>
                <button className="primary" disabled={!!current && !dirty}>
                  <Save />
                  {busy === 'saving'
                    ? 'Saving…'
                    : current
                      ? 'Save changes'
                      : 'Register patient'}
                </button>
              </footer>
            </fieldset>
          </form>
        </section>
      </main>
    </>
  )
}
