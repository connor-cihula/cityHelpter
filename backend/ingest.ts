import "https://deno.land/std@0.224.0/dotenv/load.ts";
import OpenAI from "https://esm.sh/openai@4";
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2';

// Get secrets from the environment
const supabaseUrl = Deno.env.get("SUPABASE_URL");
const supabaseServiceKey = Deno.env.get("SUPABASE_SERVICE_KEY");
const openaiApiKey = Deno.env.get("OPENAI_API_KEY");

// Initialize clients
const openai = new OpenAI({ apiKey: openaiApiKey });
const supabase = createClient(supabaseUrl!, supabaseServiceKey!);

async function ingestData() {
  try {
    // 1. Read the JSON file
    const text = await Deno.readTextFile("scraped_data.json");
    const documentsToIngest = JSON.parse(text);
    console.log(`Found ${documentsToIngest.length} chunks to ingest.`);

    // 2. Process each document chunk
    for (const doc of documentsToIngest) {
      // We assume the content is already chunked and just needs embedding
      const content = doc.content;
      console.log(`\nProcessing chunk...`);

      // 3. Generate embedding with OpenAI
      const embeddingResponse = await openai.embeddings.create({
        model: "text-embedding-ada-002",
        input: content,
      });
      const embedding = embeddingResponse.data[0].embedding;
      console.log("  - Embedding generated.");

      // 4. Insert into Supabase
      const { error } = await supabase
        .from('documents')
        .insert({ content: content, embedding: embedding });

      if (error) {
        console.error("  - Error inserting document:", error.message);
      } else {
        console.log("  - Chunk successfully inserted into the database.");
      }
    }

    console.log("\nIngestion complete.");
  } catch (err) {
    console.error("An error occurred:", err.message);
  }
}

ingestData();