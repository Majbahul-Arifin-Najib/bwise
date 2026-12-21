import { CircleCheck, Link2 } from 'lucide-react'
import { formatBDT, formatNumber } from '../lib/numbers.js'
import { useForm } from '../lib/useForm.js'
import Dialog, { DialogFooter } from './Dialog.jsx'
import { FormError, SelectInput, TextInput } from './fields.jsx'
import { Button } from './ui.jsx'

const sameUnit = (a, b) => {
  const clean = (unit) => unit.trim().toLowerCase().replace(/s$/, '')
  return clean(a) === clean(b)
}
const parseFactor = (text) => (/^\d*\.?\d+$/.test(text.trim()) ? Number(text) : NaN)

function MatchForm({ item, products, onCancel, onConfirm }) {
  const labels = new Map(
    products.map((p) => [
      `${p.name} · ${p.seller.name} · ${formatBDT(p.price)} / ${p.unit.toLowerCase()}${p.stock === 'Out of stock' ? ' · out of stock' : ''} (#${p.id})`,
      p,
    ]),
  )
  const needsFactor = (product) => product && !sameUnit(item.unit, product.unit)

  const { values, field, handleSubmit, formError, saving } = useForm({
    initial: { product: '', factor: '' },
    validate: ({ product, factor }) => {
      const errors = {}
      if (!product) errors.product = 'Choose a product.'
      else if (needsFactor(labels.get(product)) && !(parseFactor(factor) >= 0.000001))
        errors.factor = 'Enter a number greater than 0.'
      return errors
    },
    onSubmit: ({ product, factor }) => {
      const chosen = labels.get(product)
      return onConfirm({ productId: chosen.id, ...(needsFactor(chosen) && { factor: parseFactor(factor) }) })
    },
  })
  const chosen = labels.get(values.product)
  const factor = needsFactor(chosen) ? parseFactor(values.factor) : 1
  const total = chosen && item.quantity * factor * chosen.price

  if (!products.length)
    return (
      <>
        <p className="mt-4 px-6 text-sm sm:px-7">No products of this type are listed yet.</p>
        <DialogFooter>
          <Button variant="secondary" onClick={onCancel}>
            Close
          </Button>
        </DialogFooter>
      </>
    )

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className="mt-5 grid gap-4 px-6 sm:px-7">
        <SelectInput {...field('product')} label="Product" required placeholder="Select a product" options={[...labels.keys()]} />
        {needsFactor(chosen) && (
          <TextInput
            {...field('factor')}
            label={`How many ${chosen.unit.toLowerCase()} make 1 ${item.unit}?`}
            required
            inputMode="decimal"
            hint="For example, 0.001 ton makes 1 kg."
          />
        )}
        {total > 0 && (
          <p className="rounded-lg bg-gray-50 px-4 py-3 text-sm">
            Total for {formatNumber(item.quantity)} {item.unit}: <strong>{formatBDT(total)}</strong>
          </p>
        )}
        <FormError message={formError} />
      </div>
      <DialogFooter>
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" icon={CircleCheck} disabled={saving}>
          Use this product
        </Button>
      </DialogFooter>
    </form>
  )
}

export default function MatchDialog({ item, products, onClose, onConfirm }) {
  return (
    <Dialog
      open={Boolean(item)}
      onClose={onClose}
      icon={Link2}
      title="Match to a product"
      text={item && `${item.name}: ${formatNumber(item.quantity)} ${item.unit}`}
    >
      <MatchForm item={item} products={products} onCancel={onClose} onConfirm={onConfirm} />
    </Dialog>
  )
}
