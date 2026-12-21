import { useEffect, useRef } from 'react'
import { TriangleAlert, X } from 'lucide-react'

/** Modal built on <dialog>, which handles Escape, focus trapping and focus return. */
export default function Dialog({ open, onClose, title, text, icon: Icon = TriangleAlert, wide, children }) {
  const tone = Icon === TriangleAlert ? 'bg-red-100 text-danger' : 'bg-action-soft text-action'
  const ref = useRef(null)

  useEffect(() => {
    const dialog = ref.current
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      aria-labelledby="dialog-title"
      className={`m-auto rounded-2xl bg-white text-ink backdrop:bg-ink/55 ${
        wide ? 'w-[min(880px,calc(100vw-2rem))]' : 'w-[min(560px,calc(100vw-2rem))]'
      }`}
    >
      {open && (
        <>
          <div className="px-6 pt-7 sm:px-7">
            <div className="flex items-start justify-between">
              <span className={`flex size-12 items-center justify-center rounded-full ${tone}`}>
                <Icon size={22} aria-hidden="true" />
              </span>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close dialog"
                className="rounded-lg p-2 text-muted hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-action"
              >
                <X size={20} aria-hidden="true" />
              </button>
            </div>
            <h2 id="dialog-title" className="mt-5 text-[22px] font-bold">
              {title}
            </h2>
            <p className="mt-2 text-[15px] text-muted">{text}</p>
          </div>
          {children}
        </>
      )}
    </dialog>
  )
}

export function DialogFooter({ children }) {
  return (
    <div className="mt-6 flex flex-wrap justify-end gap-3 border-t border-line bg-gray-50 px-6 py-5 sm:px-7">
      {children}
    </div>
  )
}
