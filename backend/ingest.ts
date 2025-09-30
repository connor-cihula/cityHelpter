import "https://deno.land/std@0.224.0/dotenv/load.ts";
import OpenAI from "https://esm.sh/openai@4";
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2';

// Get secrets from the environment
const supabaseUrl = Deno.env.get("SUPABASE_URL");
const supabaseServiceKey = Deno.env.get("SUPABASE_SERVICE_KEY");
const openaiApiKey = Deno.env.get("OPENAI_API_KEY");

// Dummy documents to be vectorized
const documentsToIngest = [
  "Provo's city hall is located at 445 W Center St, Provo, UT 84601.",
  "The Provo City Library is a public library serving the residents of Provo, Utah. It is located at 550 North University Avenue.",
];

// Initialize clients
const openai = new OpenAI({ apiKey: openaiApiKey });
const supabase = createClient(supabaseUrl!, supabaseServiceKey!);

async function ingestData() {
  console.log("Starting ingestion...");

  for (const doc of documentsToIngest) {
    console.log(`\nProcessing document: "${doc}"`);

    // 1. Generate embedding with OpenAI
    const embeddingResponse = await openai.embeddings.create({
      model: "text-embedding-ada-002",
      input: doc,
    });
    const embedding = embeddingResponse.data[0].embedding;
    console.log("  - Embedding generated.");

    // 2. Insert into Supabase
    const { error } = await supabase
      .from('documents')
      .insert({ content: doc, embedding: embedding });

    if (error) {
      console.error("  - Error inserting document:", error.message);
    } else {
      console.log("  - Document successfully inserted into the database.");
    }
  }

  console.log("\nIngestion complete.");
}

ingestData();