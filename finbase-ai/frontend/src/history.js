export function historyFor(turns) {
  // Only send user topics from this conversation. An unsupported question
  // ends the previous topic so a later pronoun cannot resurrect it.
  const boundary = turns.findLastIndex(t => t.mode === 'abstention')
  return turns.slice(boundary+1).filter(t => t.sources?.length)
    .map(t => t.question)
    .filter(q => !/^(?:(?:what|how|if|about|and|then|it|that|i|can|close|after|within|before|at|in|months?|years?|days?|later|early|exactly|completing|\d+)\b[\s,?.!-]*)+$/i.test(q))
    .slice(-4)
}
