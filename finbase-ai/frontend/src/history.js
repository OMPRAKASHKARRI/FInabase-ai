export function historyFor(turns) {
  // Only send user topics from this conversation. An unsupported question
  // ends the previous topic so a later pronoun cannot resurrect it.
  const boundary = turns.findLastIndex(t => t.mode === 'abstention')
  return turns.slice(boundary+1).filter(t => t.sources?.length && !t.error && t.question?.trim())
    .map(t => {
      const ids=[...new Set(t.sources.map(r=>r.chunk_id).filter(id=>/^[0-9a-f]{16}$/.test(id)))].slice(0,5)
      return ids.length ? {question:t.question,chunk_ids:ids} : t.question
    })
    // Legacy chats may lack source IDs.
    .filter(q => typeof q!=='string' || !/^(?:(?:what|how|if|about|and|then|it|that|i|can|close|after|within|before|at|in|months?|years?|days?|later|early|exactly|completing|\d+)\b[\s,?.!-]*)+$/i.test(q))
    .slice(-4)
}


export function restoreChats(raw, fresh) {
  let saved
  try { saved=JSON.parse(raw||'null') } catch { return [fresh()] }
  if (!Array.isArray(saved)) return [fresh()]
  const chats=saved.filter(c=>c?.id && Array.isArray(c.turns)).map(c=>({
    ...c, title:c.title || 'New chat',
    turns:c.turns.filter(t=>typeof t?.question==='string').map(t=>
      t.answer||t.error ? t : {...t,error:'Request interrupted. Please retry.'}
    )
  }))
  return chats.length ? chats : [fresh()]
}

export async function requestAnswer(api,question,id,turns) {
  const history=historyFor(turns)
  const post=items=>api.post('/chat',{question,history:items,session_id:id})
  try { return await post(history) }
  catch (error) {
    // An old browser may still reference chunks from an earlier index.
    if (error.response?.status!==422 || !history.some(h=>h.chunk_ids)) throw error
    return post(history.map(h=>h.question||h))
  }
}
