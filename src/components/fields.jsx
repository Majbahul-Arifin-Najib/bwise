import { useRef } from 'react'
import { Calendar, ChevronDown, Search } from 'lucide-react'
import { parseDMY, toDMY } from '../lib/dates.js'
import { tidyNumber } from '../lib/numbers.js'

const boxClass = (error) =>
  `h-12 w-full rounded-lg border bg-white px-4 text-[15px] text-ink outline-none placeholder:text-gray-400 focus:ring-2 ${
    error ? 'border-danger focus:ring-danger/30' : 'border-line focus:border-action focus:ring-action/30'
  }`

function Field({ id, label, required, hint, error, children }) {
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-2 block text-sm font-medium">
        {label}
        {required && ' *'}
      </label>
      {children}
      {error ? (
        <p id={`${id}-error`} className="mt-1.5 text-[13px] text-danger-text">
          {error}
        </p>
      ) : (
        hint && (
          <p id={`${id}-hint`} className="mt-1.5 text-[13px] text-muted">
            {hint}
          </p>
        )
      )}
    </div>
  )
}

const describe = ({ id, required, hint, error }) => ({
  'aria-required': required || undefined,
  'aria-invalid': Boolean(error),
  'aria-describedby': error ? `${id}-error` : hint ? `${id}-hint` : undefined,
})

export function TextInput({ label, required, hint, error, trailing, ...input }) {
  const meta = { id: input.id, label, required, hint, error }
  return (
    <Field {...meta}>
      <div className="relative">
        <input
          {...describe(meta)}
          className={`${boxClass(error)} ${trailing ? 'pr-16' : ''}`}
          {...input}
        />
        {trailing}
      </div>
    </Field>
  )
}

export function TextArea({ label, required, hint, error, ...input }) {
  const meta = { id: input.id, label, required, hint, error }
  return (
    <Field {...meta}>
      <textarea {...describe(meta)} rows={4} className={`${boxClass(error)} h-auto! resize-y py-3`} {...input} />
    </Field>
  )
}

/** Compact controls for filtering a list. */
export function SearchInput({ label, value, onChange, placeholder }) {
  return (
    <div className="relative">
      <Search size={16} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3.5 -translate-y-1/2 text-muted" />
      <input
        type="search"
        aria-label={label}
        placeholder={placeholder}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-10 w-full rounded-lg border border-line bg-white pr-3 pl-10 text-sm outline-none placeholder:text-gray-400 focus:border-action focus:ring-2 focus:ring-action/30"
      />
    </div>
  )
}

export function FilterSelect({ label, value, options, onChange }) {
  return (
    <div className="relative">
      <select
        aria-label={label}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-10 w-full appearance-none rounded-lg border border-line bg-white pr-10 pl-3.5 text-sm outline-none focus:border-action focus:ring-2 focus:ring-action/30"
      >
        {options.map((option) => (
          <option key={option}>{option}</option>
        ))}
      </select>
      <ChevronDown size={16} aria-hidden="true" className="pointer-events-none absolute top-1/2 right-3.5 -translate-y-1/2 text-muted" />
    </div>
  )
}

export function SelectInput({ label, required, hint, error, placeholder, options, ...select }) {
  const meta = { id: select.id, label, required, hint, error }
  return (
    <Field {...meta}>
      <div className="relative">
        <select
          {...describe(meta)}
          className={`${boxClass(error)} appearance-none pr-11 disabled:cursor-not-allowed disabled:bg-gray-50 ${
            select.value ? '' : 'text-gray-400!'
          }`}
          {...select}
        >
          {placeholder && (
            <option value="" disabled>
              {placeholder}
            </option>
          )}
          {options.map((option) => (
            <option key={option} value={option} className="text-ink">
              {option}
            </option>
          ))}
        </select>
        <ChevronDown
          size={18}
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 right-4 -translate-y-1/2 text-muted"
        />
      </div>
    </Field>
  )
}

export function MoneyInput({ label, required, hint, error, onBlur, setValue, ...input }) {
  const meta = { id: input.id, label, required, hint, error }
  return (
    <Field {...meta}>
      <div className="relative">
        <span
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-px left-px flex w-14 items-center justify-center rounded-l-lg border-r border-line bg-gray-50 text-sm text-muted"
        >
          BDT
        </span>
        <input
          inputMode="decimal"
          placeholder="0"
          {...describe(meta)}
          className={`${boxClass(error)} pl-[68px]`}
          onBlur={(event) => {
            onBlur(event)
            setValue(tidyNumber(event.target.value))
          }}
          {...input}
        />
      </div>
    </Field>
  )
}

/** A DD/MM/YYYY text box, with a button that opens the browser's date picker. */
export function DateInput({ label, required, hint, error, setValue, ...input }) {
  const pickerRef = useRef(null)
  const meta = { id: input.id, label, required, hint, error }
  return (
    <Field {...meta}>
      <div className="relative">
        <input
          inputMode="numeric"
          placeholder="DD/MM/YYYY"
          maxLength={10}
          {...describe(meta)}
          className={`${boxClass(error)} pr-12`}
          {...input}
        />
        <input
          ref={pickerRef}
          type="date"
          tabIndex={-1}
          aria-hidden="true"
          value={parseDMY(input.value)}
          onChange={(event) => setValue(toDMY(event.target.value))}
          className="pointer-events-none absolute right-0 bottom-0 size-px opacity-0"
        />
        <button
          type="button"
          aria-label={`Choose ${label.toLowerCase()}`}
          onClick={() => pickerRef.current.showPicker()}
          className="absolute inset-y-0 right-0 flex w-12 items-center justify-center rounded-r-lg text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-action"
        >
          <Calendar size={18} aria-hidden="true" />
        </button>
      </div>
    </Field>
  )
}

export function ChoiceInput({ label, required, options, dots, name, value, error, onChange }) {
  return (
    <fieldset className="min-w-0">
      <legend className="mb-2 block text-sm font-medium">
        {label}
        {required && ' *'}
      </legend>
      <div className="grid grid-cols-3 gap-2">
        {options.map((option) => (
          <label
            key={option}
            className={`flex h-12 cursor-pointer items-center justify-center gap-2 rounded-lg border px-1 text-center text-sm font-medium has-focus-visible:ring-2 has-focus-visible:ring-action/40 ${
              option === value ? 'border-action bg-action-soft text-action' : 'border-line bg-white hover:bg-gray-50'
            }`}
          >
            <input
              type="radio"
              name={name}
              value={option}
              checked={option === value}
              onChange={onChange}
              className="sr-only"
            />
            <span className={`size-2 shrink-0 rounded-full ${dots[option]}`} aria-hidden="true" />
            {option}
          </label>
        ))}
      </div>
      {error && <p className="mt-1.5 text-[13px] text-danger-text">{error}</p>}
    </fieldset>
  )
}

/** A problem with the whole form, such as the server being unreachable. */
export function FormError({ message }) {
  if (!message) return null
  return (
    <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-danger-text">
      {message}
    </p>
  )
}

/** One titled block inside a form card. */
export function FormSection({ title, text, children }) {
  return (
    <section className="border-b border-line p-5 sm:p-8">
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="mt-1 text-sm text-muted">{text}</p>
      <div className="mt-5 grid gap-6 md:grid-cols-2">{children}</div>
    </section>
  )
}

export function FormFooter({ note, error, children }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4 rounded-b-xl bg-gray-50 px-5 py-5 sm:px-8">
      <p className="text-sm text-muted">{note}</p>
      <div className="flex flex-wrap gap-3">{children}</div>
      <div className="w-full empty:hidden">
        <FormError message={error} />
      </div>
    </div>
  )
}
