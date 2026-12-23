// Only the reviewed transcript leaves this UI for the tutor API.
function createVoiceControls() {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition
  const synth = window.speechSynthesis
  const el = selector => document.querySelector(selector)
  let reader, mic, timer

  function state(message, mode = "idle") {
    const box = el("#voice")
    if (!box) return
    box.dataset.mode = mode
    el("#voiceStatus").textContent = message
    const listen = el("#listen")
    if (listen) {
      listen.disabled = !Recognition || mode === "waiting"
      listen.setAttribute("aria-pressed", String(!!mic))
      listen.querySelector("span").textContent = mic ? "Finish speaking" : "Tap to speak"
      el("#voiceText").readOnly = !!mic || mode === "waiting"
      el("#voiceSend").disabled = !!mic || mode === "waiting"
    }
    el("#replay").disabled = !synth || mode === "waiting"
    el("#replay span").textContent = reader ? "Stop audio" : "Listen again"
  }
  function stop() {
    clearTimeout(timer)
    const active = mic, sound = reader
    mic = reader = null
    if (sound) synth.cancel()
    if (active) active.abort()
    state(Recognition ? "Ready" : "Type your answer or use keyboard dictation.")
  }

  function speak(text) {
    stop()
    if (!synth || !window.SpeechSynthesisUtterance) return state("No speech output. Read the question below.")
    const u = new SpeechSynthesisUtterance(text)
    const voices = synth.getVoices().filter(v => /^en[-_]/i.test(v.lang))
    const choice = voices.find(v => /Natural|Samantha|Google US English|Ava/i.test(v.name))
      || voices.find(v => v.lang === "en-US") || voices[0]
    u.lang = choice?.lang || "en-US"
    if (choice) u.voice = choice
    u.rate = 0.94
    reader = u
    const fail = () => {
      if (reader !== u) return
      stop()
      state("Audio couldn't play. Tap Listen again or read the question.")
    }
    u.onstart = () => {
      if (reader !== u) return
      clearTimeout(timer)
      state("Tutor speaking…", "playing")
    }
    u.onerror = fail
    u.onend = () => {
      if (reader !== u) return
      clearTimeout(timer)
      reader = null
      state(!el("#listen") ? "Practice complete" : Recognition ? "Your turn" : "Type or use your keyboard’s microphone.")
    }
    state("Starting audio…", "playing")
    timer = setTimeout(fail, 6000)
    try { synth.speak(u) } catch { fail() }
  }
  function listen() {
    if (mic) {
      mic.stop()
      return
    }
    stop()
    if (!Recognition) return
    const field = el("#voiceText"), original = field.value.trim()
    const rec = new Recognition()
    rec.lang = "en-US"
    rec.interimResults = true
    rec.continuous = false
    mic = rec
    let transcript = ""
    const finish = message => {
      if (mic !== rec) return
      mic = null
      clearTimeout(timer)
      const combined = [original,transcript].filter(Boolean).join(" ")
      field.value = combined.slice(0,field.maxLength)
      state(combined.length > field.maxLength ? "Answer trimmed to 400 characters. Check before sending." : message)
    }
    rec.onstart = () => { if (mic === rec) state("Listening…", "listening") }
    rec.onresult = e => {
      if (mic !== rec) return
      transcript = Array.from(e.results, r => r[0].transcript.trim()).join(" ")
      field.value = [original,transcript].filter(Boolean).join(" ").slice(0,field.maxLength)
    }
    rec.onend = () => finish(transcript ? "Check your answer, then send." : "No speech heard. Try again or type.")
    rec.onerror = e => finish(({
      "not-allowed":"Allow microphone access for this site or type your answer.",
      "service-not-allowed":"Speech recognition is blocked. Use keyboard dictation or type.",
      "audio-capture":"Microphone unavailable. Check your input device or type.",
      "network":"Speech service unavailable. Try again or use keyboard dictation.",
      "no-speech":"No speech heard. Tap to try again."
    })[e.error] || "Couldn't hear you. Try again or type your answer.")
    state("Waiting for microphone…", "listening")
    timer = setTimeout(() => {
      if (mic === rec) {
        finish("Listening stopped. Check your answer before sending.")
        rec.abort()
      }
    }, 45000)
    try { rec.start() } catch { finish("Couldn’t start the microphone. Try again or type.") }
  }
  function bind(text) {
    el("#replay").onclick = () => reader ? stop() : speak(text)
    if (el("#listen")) el("#listen").onclick = listen
    speak(text)
  }
  window.addEventListener("pagehide", stop)
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && (mic || reader)) stop()
  })
  // Populate the platform voice list before the first user gesture.
  synth?.getVoices()
  return { bind, stop, state, canListen: !!Recognition }
}
