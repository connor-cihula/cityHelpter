import OpenAI from "https://esm.sh/openai@4";
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2';
import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

// Initialize clients from environment variables
const openai = new OpenAI({ apiKey: Deno.env.get("OPENAI_KEY")! });
const supabase = createClient(
  Deno.env.get("PUBLIC_SUPABASE_URL")!,
  Deno.env.get("PUBLIC_SUPABASE_ANON_KEY")!
);

serve(async (req) => {
  try {
    const { question } = await req.json();
    
    console.log(`\n=== New Request ===`);
    console.log(`Question:`);
    console.log(question);

    // 1. Generate an embedding for the user's question
    const embeddingResponse = await openai.embeddings.create({
      model: "text-embedding-ada-002",
      input: question,
    });
    const questionEmbedding = embeddingResponse.data[0].embedding;

    // 2. Query Supabase for similar documents
    const { data: documents, error } = await supabase.rpc('match_documents', {
      query_embedding: questionEmbedding,
      match_threshold: 0.70,
      match_count: 5,
    });

    if (error) {
      throw new Error(`Error querying documents: ${error.message}`);
    }
    
    console.log(`\nRetrieved ${documents?.length || 0} documents:`);
    documents?.forEach((doc: any, i: number) => {
      console.log(`\n--- Document ${i} ---`);
      console.log(`Similarity: ${doc.similarity}`);
      console.log(`Content:`);
      console.log(doc.content);
    });

    // 3. Augment the prompt with the retrieved documents
    const contextText = documents?.map((doc: any) => doc.content).join("\n---\n") || "";

    const augmentedPrompt = `
      You are a helpful assistant for the city of Provo.
      Answer the user's question based on the following context.
      If the context does not provide the answer, say "I'm sorry, I don't have that information."

      Context:
      ${contextText}

      Question:
      ${question}
    `;
    
    console.log(`\nFull Augmented Prompt:`);
    console.log(augmentedPrompt);

    // 4. Generate a final answer using the augmented prompt
    const completion = await openai.chat.completions.create({
      model: "gpt-3.5-turbo",
      messages: [{ role: "user", content: augmentedPrompt }],
      temperature: 0.1,
    });

    const llmResponseText = completion.choices[0].message.content;
    
    console.log(`\nFull Response:`);
    console.log(llmResponseText);
    console.log(`\n=== End ===`);
    
    const responseData = [{ text: llmResponseText }];

    return new Response(JSON.stringify(responseData), {
      headers: { "Content-Type": "application/json" },
    });

  } catch (error) {
    console.error(`ERROR: ${error.message}`);
    const errorResponse = [{ text: `Error: ${error.message}` }];
    return new Response(JSON.stringify(errorResponse), {
      headers: { "Content-Type": "application/json" },
      status: 400,
    });
  }
});