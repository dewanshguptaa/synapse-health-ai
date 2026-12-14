import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = { title: "Synapse Health AI", description: "A patient-first telehealth and preliminary symptom assessment platform." };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
