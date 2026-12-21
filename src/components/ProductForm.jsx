import { CircleCheck } from 'lucide-react'
import { categoriesFor, STOCK_LEVELS, UNITS } from '../data/options.js'
import { tidyNumber } from '../lib/numbers.js'
import { useForm } from '../lib/useForm.js'
import { validateProduct } from '../lib/validateProduct.js'
import { useStore } from '../store.jsx'
import { ChoiceInput, FormFooter, FormSection, MoneyInput, SelectInput, TextInput } from './fields.jsx'
import { Button, Card, WithSidebar } from './ui.jsx'

const STOCK_DOTS = {
  'In stock': 'bg-green-600',
  'Low stock': 'bg-amber-600',
  'Out of stock': 'bg-red-600',
}

/** `renderAside` and `quantityHint` receive the live form values. */
export default function ProductForm({
  initial,
  onSubmit,
  submitLabel,
  footerNote,
  priceHint,
  quantityHint,
  focusPrice,
  renderAside,
}) {
  const { values, setValue, field, handleSubmit, formError, saving } = useForm({
    initial,
    validate: validateProduct,
    onSubmit,
  })
  const { account } = useStore()
  const categories = categoriesFor(account.accountType)
  const quantity = field('quantity')

  return (
    <WithSidebar aside={renderAside(values)}>
      <Card>
        <form onSubmit={handleSubmit} noValidate>
          <FormSection title="Product details" text="What you are selling. Buyers see these details on your product.">
            <div className="md:col-span-2">
              <TextInput
                {...field('name')}
                label="Product name"
                required
                placeholder="e.g. Shah Special Cement (50 kg)"
                hint="Include size or grade, for example 50 kg or 12 mm."
              />
            </div>
            <SelectInput
              {...field('category')}
              label="Category"
              required
              placeholder="Select category"
              options={categories}
              hint={`${account.typeLabel.replace(' Seller', '')} categories: ${categories.join(', ')}.`}
            />
            <TextInput
              {...field('brand')}
              label="Brand"
              required
              placeholder="e.g. Shah Cement"
              hint={'Write "Generic" if the product has no brand.'}
            />
          </FormSection>

          <FormSection title="Unit & price" text="Set the price for one unit. You can change it at any time.">
            <SelectInput
              {...field('unit')}
              label="Unit"
              required
              placeholder="Select unit"
              options={Object.keys(UNITS)}
              hint="For example bag, ton, piece or cft."
            />
            <MoneyInput
              {...field('price')}
              setValue={(value) => setValue('price', value)}
              label="Unit price"
              required
              hint={priceHint}
              autoFocus={focusPrice}
            />
          </FormSection>

          <FormSection title="Stock availability" text="Let buyers know whether they can order this product now.">
            <ChoiceInput
              {...field('stock')}
              label="Stock availability"
              required
              options={STOCK_LEVELS}
              dots={STOCK_DOTS}
            />
            <TextInput
              {...quantity}
              onBlur={(event) => {
                quantity.onBlur(event)
                setValue('quantity', tidyNumber(event.target.value))
              }}
              label="Available quantity"
              inputMode="numeric"
              placeholder="e.g. 500"
              hint={quantityHint(values)}
            />
          </FormSection>

          <FormFooter note={footerNote} error={formError}>
            <Button variant="secondary" to="/products">
              Cancel
            </Button>
            <Button type="submit" icon={CircleCheck} disabled={saving}>
              {submitLabel}
            </Button>
          </FormFooter>
        </form>
      </Card>
    </WithSidebar>
  )
}
