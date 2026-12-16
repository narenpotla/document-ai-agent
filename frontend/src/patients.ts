import axios from 'axios'

export const api = axios.create({
  baseURL: '/api',
  headers: { 'X-Portal-Request': '1' },
  timeout: 45000,
})
export const addressFields = {
  full_address: 'Full address',
  house_number: 'House number',
  street: 'Street',
  area: 'Area / Locality',
  city: 'City',
  district: 'District',
  state: 'State',
  pin_code: 'PIN code',
  country: 'Country',
}
export const addressKeys = Object.keys(
  addressFields,
) as (keyof typeof addressFields)[]
export const blank = {
  name: '',
  id_number: '',
  sex: '',
  date_of_birth: '',
  age: '',
  phone_number: '',
  full_address: '',
  house_number: '',
  street: '',
  area: '',
  city: '',
  district: '',
  state: '',
  pin_code: '',
  country: '',
}
export type Form = typeof blank
export type Summary = {
  id: number
  patient_number: string
  name: string
  sex: string | null
  age: number | null
}
export type DocumentData = {
  name?: string
  id_number?: string
  sex?: string
  date_of_birth?: string
  age?: number
  phone_number?: string
  address?: Partial<Pick<Form, keyof typeof addressFields>>
}
export type Patient = DocumentData & {
  id: number
  patient_number: string
  patient_uuid: string
  created_at: string
  updated_at: string
}

export function localDate() {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10)
}

export function ageFrom(dob: string) {
  const now = localDate()
  if (!dob || dob > now) return ''
  return String(
    Number(now.slice(0, 4)) -
      Number(dob.slice(0, 4)) -
      Number(now.slice(5) < dob.slice(5)),
  )
}

export function toForm(data: DocumentData): Form {
  const flat = { ...data, ...data.address }
  const result = { ...blank }
  for (const key of Object.keys(blank) as (keyof Form)[])
    result[key] = String(flat[key] ?? '')
  if (result.date_of_birth) result.age = ageFrom(result.date_of_birth)
  if (/^[mf]$/i.test(result.sex))
    result.sex = result.sex.toLowerCase() === 'm' ? 'Male' : 'Female'
  return result
}

export function payload(form: Form) {
  return {
    name: form.name.trim(),
    id_number: form.id_number.trim() || null,
    sex: form.sex || null,
    date_of_birth: form.date_of_birth || null,
    age: form.age === '' ? null : Number(form.age),
    phone_number: form.phone_number.trim() || null,
    address: Object.fromEntries(
      addressKeys.map((k) => [k, form[k].trim() || null]),
    ),
  }
}

export function message(error: unknown) {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail))
      return String(detail[0].msg).replace(/^Value error, /, '')
  }
  return 'Unable to complete the request. Check your connection and try again.'
}
