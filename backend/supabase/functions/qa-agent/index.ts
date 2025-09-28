import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

// This is the hardcoded response data ElevenLabs expects.
const responseData = [
  {
    text: "This is a test response from the Supabase webhook. It is working correctly!",
  },
];

serve(async (req) => {
  // This function handles incoming webhook requests.
  const responseBody = JSON.stringify(responseData);

  // Return the JSON response with the correct content-type header.
  return new Response(responseBody, {
    headers: { "Content-Type": "application/json" },
  });
});