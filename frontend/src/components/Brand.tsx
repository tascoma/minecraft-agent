import { APP } from '../utils/brand.ts'

/** The app's icon and name. */
export function Brand() {
  return (
    <div className="brand">
      <span className="brand-mark">
        <Mark size={18} />
      </span>
      {APP.name}
    </div>
  )
}

/** Only the drawing, in the text's colour. */
export function Mark({ size, strokeWidth = 2 }: { size: number; strokeWidth?: number }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={APP.mark} />
    </svg>
  )
}
