import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

serve(async (req) => {
  try {
    const { question } = await req.json();
    if (!question) throw new Error("No question provided");

    console.log(`🧠 Web search request: "${question}"`);

    const res = await fetch("https://api.openai.com/v1/responses", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${Deno.env.get("OPENAI_KEY")!}`,
      },
      body: JSON.stringify({
        model: "gpt-4o-mini",
        input: question,
        tools: [{ type: "web_search" }],
      }),
    });

    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`OpenAI API error ${res.status}: ${errText}`);
    }

    const data = await res.json();

    // --- Extract the model’s final text output safely ---
    let answer = "";

    if (data.output_text) {
      // Direct responses (no tools used)
      answer = data.output_text;
    } else if (Array.isArray(data.output)) {
      // Tool-based responses (e.g., web_search)
      const texts = data.output.flatMap((item) =>
        (item.content || [])
          .filter((part) => part.type === "output_text" && part.text)
          .map((part) => part.text)
      );
      answer = texts.join("\n").trim();
    }

    if (!answer) {
      console.warn("⚠️ No answer text found:", JSON.stringify(data));
      answer = "(No text returned)";
    }

    console.log(`✅ Final Answer: "${answer}"`);

    return new Response(JSON.stringify([{ text: answer }]), {
      headers: { "Content-Type": "application/json" },
    });
  } catch (err) {
    console.error("❌ Error:", err.message);
    return new Response(JSON.stringify([{ text: `Error: ${err.message}` }]), {
      headers: { "Content-Type": "application/json" },
      status: 400,
    });
  }
});
