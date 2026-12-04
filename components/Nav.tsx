"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { PROJECTS } from "@/lib/projects";

export default function Nav() {
  const path = usePathname();
  return (
    <nav className="site" aria-label="Sheets">
      <Link href="/" className="brand" aria-current={path === "/" ? "page" : undefined}>Morning sheets</Link>
      {PROJECTS.map((p) => (
        <Link key={p.slug} href={`/${p.slug}`} aria-current={path === `/${p.slug}` ? "page" : undefined}>{p.name}</Link>
      ))}
    </nav>
  );
}
