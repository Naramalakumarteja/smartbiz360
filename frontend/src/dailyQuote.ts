export type DailyQuote = {
  text: string;
};

export const DAILY_QUOTES: readonly DailyQuote[] = [
  { text: "Make one useful decision today, then give it your full attention." },
  { text: "Consistency turns small improvements into a system you can trust." },
  { text: "Good data informs the choice; clear thinking makes it useful." },
  { text: "Progress is often the quiet work you repeat when nobody is watching." },
  { text: "A better question can be more valuable than a faster answer." },
  { text: "Focus on the next meaningful step, not every possible step." },
  { text: "Build habits that make good work easier to repeat." },
  { text: "Clarity is a competitive advantage. Make the complicated understandable." },
  { text: "Treat every setback as information for your next attempt." },
  { text: "A strong team turns different perspectives into better decisions." },
  { text: "Measure what matters, learn from what changes, and adjust with intent." },
  { text: "Small improvements compound when you give them enough time." },
  { text: "Choose thoughtful progress over the appearance of constant activity." },
  { text: "Every useful insight begins with the willingness to look closer." },
  { text: "Stay curious about the problem before getting attached to a solution." },
  { text: "Reliable results come from clear priorities and repeatable processes." },
  { text: "Make room for deep work; important things rarely grow from distraction." },
  { text: "Listen carefully, test your assumptions, and let evidence change your mind." },
  { text: "Momentum starts when you make the next step small enough to begin." },
  { text: "Better systems help ordinary effort produce extraordinary consistency." },
  { text: "Use yesterday's lessons without letting yesterday set today's limits." },
  { text: "A thoughtful pause can save hours of work in the wrong direction." },
  { text: "Turn ambition into a plan, and the plan into one action today." },
  { text: "Aim to leave the work clearer, kinder, and more useful than you found it." },
] as const;

export function getLocalDateKey(now: Date = new Date()): string {
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function getQuoteStorageKey(email: string): string {
  return `nexora-quote-of-day:${email.trim().toLowerCase()}`;
}

export function getDailyQuote(email: string, now: Date = new Date()): DailyQuote {
  const normalizedEmail = email.trim().toLowerCase();
  const [year, month, day] = getLocalDateKey(now).split("-").map(Number);
  const dayNumber = Math.floor(Date.UTC(year, month - 1, day) / 86_400_000);
  const accountOffset = Array.from(normalizedEmail).reduce(
    (total, character) => (total + character.charCodeAt(0)) % DAILY_QUOTES.length,
    0,
  );
  return DAILY_QUOTES[(dayNumber + accountOffset) % DAILY_QUOTES.length];
}
