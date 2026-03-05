import { NextResponse } from "next/server";
import { GoogleGenAI, Type } from "@google/genai";
import { supabase } from "@/lib/supabase";

// Initialize Gemini Client
const ai = new GoogleGenAI({ apiKey: process.env.GEMINI_API_KEY });
const MODEL = "gemini-3.1-flash-lite-preview";

export async function POST(req: Request) {
    const { query } = await req.json();

    if (!query) {
        return NextResponse.json({ error: "Query is required" }, { status: 400 });
    }

    const encoder = new TextEncoder();

    const stream = new ReadableStream({
        async start(controller) {
            const sendEvent = (type: string, data: any) => {
                controller.enqueue(encoder.encode(`event: ${type}\ndata: ${JSON.stringify(data)}\n\n`));
            };

            try {
                // Step 1: Search with Jina
                sendEvent("log", { message: `🔍 Searching Jina API for: "${query}"` });
                const searchRes = await fetch(`https://s.jina.ai/${encodeURIComponent(query)}`, {
                    headers: {
                        "Accept": "application/json",
                        ...(process.env.JINA_API_KEY ? { "Authorization": `Bearer ${process.env.JINA_API_KEY}` } : {})
                    }
                });

                if (!searchRes.ok) {
                    throw new Error(`Jina Search failed with status ${searchRes.status}`);
                }

                const searchData = await searchRes.json();
                const items = searchData.data || [];
                const MAX_LINKS = 10;
                const topLinks = items.slice(0, MAX_LINKS).map((item: any) => item.url);

                sendEvent("log", { message: `✅ Found ${items.length} results. Scraping top ${topLinks.length} links...` });

                const leads = [];

                // Step 2: Scrape each link and evaluate with Gemini
                for (let i = 0; i < topLinks.length; i++) {
                    const url = topLinks[i];
                    sendEvent("log", { message: `🌐 [${i + 1}/${topLinks.length}] Scraping: ${url}` });

                    const readerRes = await fetch(`https://r.jina.ai/${encodeURIComponent(url)}`, {
                        headers: {
                            ...(process.env.JINA_API_KEY ? { "Authorization": `Bearer ${process.env.JINA_API_KEY}` } : {})
                        }
                    });

                    if (!readerRes.ok) {
                        sendEvent("log", { message: `⚠️ Failed to scrape ${url}. Skipping.` });
                        continue;
                    }

                    const articleContent = await readerRes.text();
                    // Truncate if too huge, Flash-Lite handles up to 1M but let's be safe
                    const safeContent = articleContent.slice(0, 100000);

                    // Extract Images from Markdown: ![alt](url)
                    const imageRegex = /!\[.*?\]\((.*?)\)/g;
                    const imageUrls = [];
                    let match;
                    while ((match = imageRegex.exec(safeContent)) !== null) {
                        const urlMatch = match[1];
                        // Skip SVG files directly from URL parsing
                        if (!urlMatch.toLowerCase().includes('.svg')) {
                            imageUrls.push(urlMatch);
                        }
                    }

                    // Limit to top 3 images to save tokens/time
                    const topImageUrls = imageUrls.slice(0, 3);

                    sendEvent("log", { message: `📸 Found ${imageUrls.length} supported images. Downloading top ${topImageUrls.length} for multimodal analysis...` });

                    const downloadedImages = [];
                    for (const imgUrl of topImageUrls) {
                        try {
                            const imgRes = await fetch(imgUrl);
                            if (imgRes.ok) {
                                const mimeType = imgRes.headers.get('content-type') || 'image/jpeg';
                                // Double-check MIME before pushing to Gemini payload
                                if (!mimeType.includes("svg")) {
                                    const arrayBuffer = await imgRes.arrayBuffer();
                                    const base64 = Buffer.from(arrayBuffer).toString('base64');
                                    downloadedImages.push({
                                        inlineData: {
                                            data: base64,
                                            mimeType: mimeType
                                        }
                                    });
                                }
                            }
                        } catch (e) {
                            sendEvent("log", { message: `⚠️ Failed to fetch image ${imgUrl}` });
                        }
                    }

                    sendEvent("log", { message: `🧠 Analyzing the extracted text and ${downloadedImages.length} images with ${MODEL}...` });

                    const prompt = `You are an expert Senior Art Director and 3D Architectural Visualization Consultant. 
Your task is to analyze architectural project texts and images to identify potential clients for "Renderus", a high-end 3D rendering studio.

Evaluate if the project is a concept/unbuilt and strictly grade the quality of the 3D visual presentation. 

Here is the scraped project article:
URL: ${url}
CONTENT:
${safeContent}
`;

                    const LeadSchema = {
                        type: Type.OBJECT,
                        properties: {
                            project_metadata: {
                                type: Type.OBJECT,
                                properties: {
                                    architecture_studio: { type: Type.STRING },
                                    location_city: { type: Type.STRING },
                                    project_name: { type: Type.STRING },
                                    project_status: { type: Type.STRING, description: "concept, competition, under_construction, or completed" },
                                    visuals_type: { type: Type.STRING, description: "render, photograph, sketch, or mixed" }
                                },
                            },
                            lead_analysis: {
                                type: Type.OBJECT,
                                properties: {
                                    render_quality_score: { type: Type.INTEGER, description: "1-10 (If photographs, set to 0. If renders, 1 = basic SketchUp/Lumion; 10 = hyper-realistic Corona/V-Ray)" },
                                    suspected_software: { type: Type.STRING, description: "Guess the software used based on context" },
                                    critique: { type: Type.STRING, description: "Provide a 1-sentence harsh but professional critique of the 3D renders." },
                                    pitch_angle: { type: Type.STRING, description: "Write a 1-sentence customized sales angle for Renderus." }
                                }
                            }
                        }
                    };

                    const response = await ai.models.generateContent({
                        model: MODEL,
                        contents: [prompt, ...downloadedImages],
                        config: {
                            responseMimeType: "application/json",
                            responseSchema: LeadSchema,
                            systemInstruction: "Extract the exact requested b2b visualization lead fields. If it's pure photography, mark render_quality_score as 0."
                        }
                    });

                    try {
                        const parsed = JSON.parse(response.text || "{}");
                        sendEvent("lead", { url, ...parsed });
                        leads.push({ url, ...parsed });
                    } catch (e) {
                        sendEvent("log", { message: `⚠️ Failed to parse LLM response for ${url}` });
                    }
                }

                sendEvent("log", { message: `🎉 Live hunt complete. Evaluated ${topLinks.length} websites.` });
                sendEvent("done", { success: true });
                controller.close();
            } catch (err: any) {
                sendEvent("error", { message: err.message });
                controller.close();
            }
        }
    });

    return new Response(stream, {
        headers: {
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive"
        }
    });
}
