/** A cloth-bound account book: stitched spine and a rupee sign on the cover */
const Logo = ({ size = 26 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <rect x="3" y="1.5" width="18" height="21" rx="1.5" fill="#f0b429" />
    <path d="M6.6 3.6v2.2M6.6 8.1v2.2M6.6 12.6v2.2M6.6 17.1v2.2" stroke="#7d1a2e" strokeWidth="1.3" strokeLinecap="round" />
    <path d="M10 7h7.4M10 10h7.4M10 7h2.2c4.2 0 4.2 6 0 6H10l5.4 5" stroke="#3b0c17" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

export default Logo
