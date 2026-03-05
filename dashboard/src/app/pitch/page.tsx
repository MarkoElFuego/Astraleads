import { supabase } from "@/lib/supabase"
import { Megaphone } from "lucide-react"
import PitchClientView from "@/components/PitchClientView"

async function getPitchData() {
    // We need all leads and projects to build the pitch logic
    const { data: leads, error: lErr } = await supabase.from("lead_opportunities").select("*")
    const { data: projects, error: pErr } = await supabase.from("projects").select("id, project_name, architecture_studio, source_url, location_city, location_country")
    const { data: detections, error: dErr } = await supabase.from("detections").select("project_id, category, brand, product_name")

    if (lErr || pErr || dErr) {
        return { leads: [], projectsMap: {}, detections: [] }
    }

    const projectsMap = projects.reduce((acc: any, p: any) => {
        acc[p.id] = p
        return acc
    }, {})

    return { leads, projectsMap, detections }
}

export default async function PitchPage() {
    const { leads, projectsMap, detections } = await getPitchData()

    return (
        <div className="h-screen bg-slate-950 flex flex-col p-6 md:p-8">
            <header className="mb-6 shrink-0">
                <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
                    <div className="p-2 bg-purple-500/10 rounded-xl border border-purple-500/20">
                        <Megaphone className="w-6 h-6 text-purple-400" />
                    </div>
                    Brand Pitch Generator
                </h1>
                <p className="text-slate-400 mt-2">
                    Select a target manufacturer to generate a customized B2B sales dossier based on architectural specifications.
                </p>
            </header>

            <main className="flex-1 min-h-0 bg-slate-900/40 border border-white/5 rounded-2xl overflow-hidden flex flex-col">
                <PitchClientView leads={leads} projectsMap={projectsMap} detections={detections} />
            </main>
        </div>
    )
}
