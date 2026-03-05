import { supabase } from "@/lib/supabase"
import { Building2, MapPin, Briefcase } from "lucide-react"
import Link from "next/link"

async function getStudiosData() {
    const { data: projects, error: pErr } = await supabase
        .from("projects")
        .select("*")

    if (pErr) {
        return { studios: [] }
    }

    // Aggregate projects by Architecture Studio
    const studioMap: Record<string, any> = {}

    projects.forEach((p: any) => {
        const name = p.architecture_studio || "Unknown Studio"
        if (!studioMap[name]) {
            // Initialize studio record
            studioMap[name] = {
                name,
                locations: new Set([`${p.location_city}, ${p.location_country}`]),
                projects_count: 0,
                project_names: [],
                designers: new Set(),
                budget_tiers: new Set()
            }
        }

        studioMap[name].projects_count += 1
        if (p.project_name) studioMap[name].project_names.push(p.project_name)
        if (p.lead_designer) studioMap[name].designers.add(p.lead_designer)
        if (p.budget_tier) studioMap[name].budget_tiers.add(p.budget_tier)
    })

    // Convert sets to arrays for rendering
    const studios = Object.values(studioMap).map(s => ({
        ...s,
        locations: Array.from(s.locations).filter((l: any) => typeof l === 'string' && !l.includes("null")),
        designers: Array.from(s.designers).filter(Boolean),
        budget_tiers: Array.from(s.budget_tiers).filter(Boolean)
    })).sort((a, b) => b.projects_count - a.projects_count) // Sort by most projects

    return { studios }
}

export default async function StudiosPage() {
    const { studios } = await getStudiosData()

    return (
        <div className="h-screen bg-slate-950 flex flex-col p-6 md:p-8">
            <header className="mb-6 shrink-0">
                <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
                    <div className="p-2 bg-purple-500/10 rounded-xl border border-purple-500/20">
                        <Building2 className="w-6 h-6 text-purple-400" />
                    </div>
                    Architecture Studios
                </h1>
                <p className="text-slate-400 mt-2">
                    Directory of {studios.length} unique architectural firms and specifiers.
                </p>
            </header>

            <main className="flex-1 min-h-0 bg-slate-900/40 border border-white/5 rounded-2xl overflow-hidden flex flex-col">
                <div className="overflow-x-auto h-full p-6">
                    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">

                        {studios.map((studio, i) => (
                            <Link href={`/studios/${encodeURIComponent(studio.name)}`} key={i} className="bg-slate-950 rounded-2xl border border-white/5 p-6 hover:border-brand-500/30 hover:shadow-[0_0_30px_rgba(20,184,166,0.1)] transition-all group block cursor-pointer">
                                <div className="flex items-start justify-between mb-4">
                                    <h3 className="text-lg font-bold text-white group-hover:text-brand-400 transition-colors">
                                        {studio.name}
                                    </h3>
                                    <span className="bg-slate-800 text-brand-400 text-xs font-bold px-2 py-1 rounded-md">
                                        {studio.projects_count} {studio.projects_count === 1 ? 'Project' : 'Projects'}
                                    </span>
                                </div>

                                <div className="space-y-3 mb-6">
                                    {studio.locations.length > 0 && (
                                        <div className="flex items-start gap-2 text-sm text-slate-400">
                                            <MapPin className="w-4 h-4 shrink-0 mt-0.5 text-slate-500" />
                                            <span>{studio.locations.join(" • ")}</span>
                                        </div>
                                    )}
                                    {studio.designers.length > 0 && (
                                        <div className="flex items-start gap-2 text-sm text-slate-400">
                                            <Briefcase className="w-4 h-4 shrink-0 mt-0.5 text-slate-500" />
                                            <span>Specifiers: <span className="text-slate-300">{studio.designers.join(", ")}</span></span>
                                        </div>
                                    )}
                                </div>

                                <div className="flex flex-wrap gap-2">
                                    {studio.budget_tiers.map((tier: string, idx: number) => (
                                        <span key={idx} className="bg-white/5 text-slate-300 text-xs px-2 py-1 rounded-md lowercase">
                                            {tier} tier
                                        </span>
                                    ))}
                                </div>
                            </Link>
                        ))}

                    </div>
                </div>
            </main>
        </div>
    )
}
