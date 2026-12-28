export function StudioLogo({ className = "w-9 h-9" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="tms-bg" x1="6" y1="4" x2="58" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FF7E4F" />
          <stop offset="100%" stopColor="#EA580C" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="60" height="60" rx="16" fill="url(#tms-bg)" />
      {/* Minimalist white cat head */}
      <path
        d="M17 29.5V19.2c0-2.1 2.3-3.3 4-2.1l6.2 4.3c1.5-.4 3.1-.6 4.8-.6s3.3.2 4.8.6l6.2-4.3c1.7-1.2 4 0 4 2.1v10.3c1.5 2.4 2.3 5 2.3 7.7 0 8.5-7.8 14.3-17.3 14.3S14.7 45.7 14.7 37.2c0-2.7.8-5.3 2.3-7.7Z"
        fill="#FFFFFF"
      />
      {/* Cat eyes & nose */}
      <circle cx="25.5" cy="36.5" r="2.7" fill="#181B24" />
      <circle cx="38.5" cy="36.5" r="2.7" fill="#181B24" />
      <path d="M30 40.5c0-.6.5-1 1.1-1h1.8c.6 0 1.1.4 1.1 1 0 .9-1.2 2-2 2s-2-1.1-2-2Z" fill="#FF6B35" />
    </svg>
  );
}
