import { supabase } from "@/lib/supabase"
import DetectionsClientView from "@/components/DetectionsClientView"
import { PackageSearch } from "lucide-react"

async function getDetectionsData() {
    const { data: detections, error: dErr } = await supabase
        .from("detections")
        .select("*")
        .order("confidence", { ascending: false })

    const { data: projects, error: pErr } = await supabase
        .from("projects")
        .select("id, project_name, architecture_studio, source_url")

    if (dErr || pErr) {
        return { detections: [], projectsMap: {} }
    }

    const projectsMap = projects.reduce((acc: any, p: any) => {
        acc[p.id] = p
        return acc
    }, {})

    return { detections, projectsMap }
}

export default async function DetectionsPage() {
    const { detections, projectsMap } = await getDetectionsData()

    return (
        <div className="h-screen bg-slate-950 flex flex-col p-6 md:p-8">
            <header className="mb-6 shrink-0">
                <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
                    <div className="p-2 bg-blue-500/10 rounded-xl border border-blue-500/20">
                        <PackageSearch className="w-6 h-6 text-blue-400" />
                    </div>
                    Product Database
                </h1>
                <p className="text-slate-400 mt-2">
                    {detections.length} specific products and materials detected across all projects.
                </p>
            </header>

            <main className="flex-1 min-h-0">
                <DetectionsClientView initialDetections={detections} projectsMap={projectsMap} />
            </main>
        </div>
    )
}
