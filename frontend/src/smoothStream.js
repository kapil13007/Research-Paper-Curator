// smoothStream.js — buffer tokens and render them at a steady pace
// Usage: const stream = createSmoothStream(onToken)
// Call stream.push(token) for each incoming token
// Call stream.flush() when done

export function createSmoothStream(onToken, delayMs = 20) {
  const queue = []
  let timer = null
  let done = false

  function processNext() {
    if (queue.length === 0) {
      timer = null
      return
    }
    const token = queue.shift()
    onToken(token)
    timer = setTimeout(processNext, delayMs)
  }

  return {
    push(token) {
      queue.push(token)
      if (!timer) {
        timer = setTimeout(processNext, delayMs)
      }
    },
    flush() {
      done = true
      // drain remaining tokens quickly
      if (timer) clearTimeout(timer)
      while (queue.length > 0) {
        onToken(queue.shift())
      }
      timer = null
    }
  }
}