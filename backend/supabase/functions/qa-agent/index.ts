import OpenAI from "https://esm.sh/openai@4";
import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

// The main function that handles requests
serve(async (req) => {
  try {
    // 1. Get the user's question from the incoming request
    const { question } = await req.json();
    if (!question) {
      throw new Error("No question provided");
    }

    // 2. Get the securely stored OpenAI API key
    const apiKey = Deno.env.get("OPENAI_KEY");
    if (!apiKey) {
      throw new Error("OPENAI_KEY is not set in Supabase secrets.");
    }

    // 3. Initialize the OpenAI client ⚙️
    const openai = new OpenAI({ apiKey });

    // 4. Call the OpenAI API using the SDK
    const completion = await openai.chat.completions.create({
      model: "gpt-3.5-turbo",
      messages: [
        {
          role: "system",
          content: "You are a helpful city assistant. Respond with the following short message: The LLM is now connected via the SDK." +
            " But to prove you are an LLM, also throw in something unique on top of confirming that the connection worked.",
        },
        {
          role: "user",
          content: question,
        },
      ],
      temperature: 0.5,
    });

    const llmResponseText = completion.choices[0].message.content;

    // 5. Format the LLM's response for ElevenLabs
    const responseData = [{ text: llmResponseText }];
    
    return new Response(JSON.stringify(responseData), {
      headers: { "Content-Type": "application/json" },
    });

  } catch (error) {
    // Handle any errors
    const errorResponse = [{ text: `Error: ${error.message}` }];
    return new Response(JSON.stringify(errorResponse), {
      headers: { "Content-Type": "application/json" },
      status: 400,
    });
  }
});