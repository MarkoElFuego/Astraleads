"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
    Building2,
    LayoutDashboard,
    Target,
    PackageSearch,
    Settings,
    Sparkles,
    Megaphone
} from "lucide-react";

export default function Sidebar() {
    const pathname = usePathname();

    const links = [
        { href: "/", label: "Overview", icon: LayoutDashboard },
        { href: "/leads", label: "B2B Leads CRM", icon: Target },
        { href: "/live-hunt", label: "Live Hunter", icon: Sparkles },
        { href: "/pitch", label: "Brand Pitch Gen", icon: Megaphone },
        { href: "/detections", label: "Product Detections", icon: PackageSearch },
        { href: "/studios", label: "Architecture Studios", icon: Building2 },
    ];

    return (
        <aside className="w-64 border-r border-white/5 bg-slate-950/50 backdrop-blur-xl h-screen flex flex-col fixed left-0 top-0">

            {/* Brand */}
            <div className="p-6 border-b border-white/5">
                <div className="flex items-center gap-3 text-white font-bold text-xl tracking-tight">
                    <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-brand-400 to-teal-600 flex items-center justify-center shadow-lg shadow-brand-500/20">
                        <Sparkles className="w-4 h-4 text-slate-950" fill="currentColor" />
                    </div>
                    RenderLead<span className="text-brand-400">.ai</span>
                </div>
            </div>

            {/* Nav */}
            <nav className="flex-1 p-4 space-y-1 overflow-y-auto">
                {links.map((link) => {
                    const isActive = pathname === link.href;
                    const Icon = link.icon;
                    return (
                        <Link
                            key={link.href}
                            href={link.href}
                            className={`flex items-center gap-3 px-3 py-2.5 rounded-xl transition-all font-medium text-sm group ${isActive
                                ? "bg-brand-500/10 text-brand-400"
                                : "text-slate-400 hover:bg-white/5 hover:text-slate-200"
                                }`}
                        >
                            <Icon className={`w-5 h-5 ${isActive ? "text-brand-400" : "text-slate-500 group-hover:text-slate-400"}`} />
                            {link.label}
                        </Link>
                    );
                })}
            </nav>

            {/* Footer */}
            <div className="p-4 border-t border-white/5">
                <button className="flex items-center gap-3 px-3 py-2.5 rounded-xl w-full text-left text-sm font-medium text-slate-400 hover:bg-white/5 hover:text-slate-200 transition-colors">
                    <Settings className="w-5 h-5 text-slate-500" />
                    Data Settings
                </button>
            </div>

        </aside>
    );
}
