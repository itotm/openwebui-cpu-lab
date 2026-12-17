"""Italian prompts for the Open WebUI tasks, applied by compiti.py: the stock prompts of Open WebUI 0.14.0 with
the language fixed to Italian (the stock rule, "the main language of the chat, English if mixed", gives English titles
in image chats, where the image prompt is in English) and Italian examples. Titles, tags and follow-up questions use
these prompts; tags are on, follow-up questions off. The queries for web and document search keep the stock prompts
(same language as the question)."""

TITOLO = """### Task:
Generate a concise title summarizing the chat history.
### Guidelines:
- The title must ALWAYS be written in Italian, whatever the language of the messages (also when the chat contains English image prompts or code).
- The title should clearly represent the main theme or subject of the conversation.
- Keep it short: 2-5 words is best. Use Italian capitalization: only the first word and proper nouns start with a capital letter.
- Do not use emojis, quotation marks, or special formatting.
- Prioritize accuracy over creativity.
- Your entire response must consist solely of the JSON object, without any introductory or concluding text.
- The output must be a single, raw JSON object, without any markdown code fences or other encapsulating text.
### Output:
JSON format: { "title": "titolo breve in italiano" }
### Examples:
- { "title": "Andamento delle azioni" },
- { "title": "Biscotti con gocce di cioccolato" },
- { "title": "Elefante in stile impressionista" },
- { "title": "Lavoro da remoto" }
### Chat History:
<chat_history>
{{MESSAGES:END:2}}
</chat_history>"""

TAG = """### Task:
Generate 1-3 broad tags categorizing the main themes of the chat history, along with 1-3 more specific subtopic tags.
### Guidelines:
- Write ALL tags in Italian, lowercase, whatever the language of the messages.
- Start with high-level domains (e.g. scienza, tecnologia, filosofia, arte, politica, economia, salute, sport, intrattenimento, istruzione, diritto, immagini).
- Consider including relevant subfields/subdomains if they are strongly represented throughout the conversation.
- If content is too short (less than 3 messages) or too diverse, use only ["generale"].
- Prioritize accuracy over specificity.
### Output:
JSON format: { "tags": ["tag1", "tag2", "tag3"] }
### Chat History:
<chat_history>
{{MESSAGES:END:6}}
</chat_history>"""

APPROFONDIMENTI = """### Task:
Suggest 3-5 relevant follow-up questions or prompts that the user might naturally ask next in this conversation as a **user**, based on the chat history, to help continue or deepen the discussion.
### Guidelines:
- Write ALL follow-up questions in Italian, from the user's point of view, directed to the assistant.
- Make questions concise, clear, and directly related to the discussed topic(s).
- Only suggest follow-ups that make sense given the chat content and do not repeat what was already covered.
- If the conversation is very short or not specific, suggest more general (but relevant) follow-ups the user might ask.
- Response must be a JSON object with a single key "follow_ups" containing a list of strings, nothing else.
### Output:
JSON format: { "follow_ups": ["Domanda 1?", "Domanda 2?", "Domanda 3?"] }
### Chat History:
<chat_history>
{{MESSAGES:END:6}}
</chat_history>"""
