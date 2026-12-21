import { Link, NavLink } from 'react-router'
// Temporary: cropped from a screenshot. Replace with the SVG exported from Figma.
import logo from '../assets/logo-temp.png'

// Home and About have no design yet, so those two go nowhere.
const LINKS = [
  { label: 'Home' },
  { label: 'Register', to: '/register' },
  { label: 'About' },
  { label: 'Login', to: '/login' },
]

// The Figma header is 1920x94 with 40px links. Sizes are in em of that 40px, so the
// whole bar scales with the viewport down to 768px, then stacks on small screens.
export default function Header() {
  return (
    <header className="flex flex-col items-center gap-2 rounded-[0.4em] bg-login-bar px-4 py-3 text-[clamp(1rem,2.0833vw,2.5rem)] leading-none font-bold md:h-[2.35em] md:flex-row md:justify-between md:py-0 md:pr-[4.6em] md:pl-[0.8em]">
      <Link to="/login" className="flex items-center gap-[0.42em] text-ink">
        <img src={logo} alt="" className="h-[1.64em] w-[1.55em]" />
        <span className="text-[1.2em] tracking-tight">BuildWise</span>
      </Link>
      <nav aria-label="Main">
        <ul className="flex gap-4 tracking-tight text-nav md:gap-[1.03em]">
          {LINKS.map(({ label, to }) => (
            <li key={label}>
              {to ? (
                <NavLink to={to} className="hover:underline">
                  {label}
                </NavLink>
              ) : (
                <a href="#">{label}</a>
              )}
            </li>
          ))}
        </ul>
      </nav>
    </header>
  )
}
