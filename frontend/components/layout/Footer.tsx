import Link from "next/link";

export function Footer() {
  return (
    <footer className="mt-24 border-t border-white/10">
      <div className="container-page flex flex-col items-center justify-between gap-4 py-10 text-sm text-slate-500 sm:flex-row">
        <p>© {new Date().getFullYear()} RevoCart. Circular commerce for electronics.</p>
        <nav className="flex gap-6" aria-label="Footer">
          <Link href="/buy" className="hover:text-white">Buy</Link>
          <Link href="/sell" className="hover:text-white">Sell</Link>
          <Link href="/repair" className="hover:text-white">Repair</Link>
          <Link href="/price" className="hover:text-white">Price</Link>
        </nav>
      </div>
    </footer>
  );
}
