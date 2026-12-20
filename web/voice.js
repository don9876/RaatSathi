export function setupVoice(form, groq) {
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  const status = document.getElementById("speech");
  const summary = form.querySelector("summary");
  const hindi = document.documentElement.lang === "hi";
  const format =
    groq &&
    navigator.mediaDevices?.getUserMedia &&
    window.MediaRecorder &&
    ["audio/webm", "audio/mp4", "audio/ogg"].find((type) =>
      MediaRecorder.isTypeSupported(type),
    );
  if (hindi)
    document.querySelector("#voice p").textContent =
      "ब्राउज़र ऑडियो को अपनी वॉइस सेवा पर भेज सकता है। निजी जानकारी न दें।";
  if (format)
    document.querySelector("#voice p").textContent = hindi
      ? "वॉइस सेवा को अधिकतम 30 सेकंड की आवाज़ भेजी जाएगी। रिकॉर्डिंग रद्द करने के लिए यह भाग बंद करें।"
      : "A speech service processes up to 30 seconds of audio. Close this section to discard before upload.";
  if ((!format && !Speech) || !window.isSecureContext) {
    document.getElementById("voice").hidden = true;
    status.textContent = hindi
      ? "आवाज़ उपलब्ध नहीं। HTTPS या localhost पर Chrome आज़माएँ।"
      : "Voice unavailable here. Try Chrome on HTTPS or localhost.";
    return;
  }
  const { mic, phrase, language, hint } = form.elements;
  const submit = form.querySelector('[type="submit"]');
  let active;
  function finish(message = "") {
    const session = active;
    active = null;
    mic.textContent = hindi ? "बोलें" : "Speak";
    language.disabled = phrase.readOnly = submit.disabled = false;
    if (session) hint.disabled = false;
    status.textContent = message;
    session?.abort();
  }
  document.getElementById("voice").hidden = false;
  function applyText(text) {
    if (!text)
      return finish(hindi ? "आवाज़ सुनाई नहीं दी।" : "No speech detected.");
    if (text.length > phrase.maxLength)
      return finish(hindi ? "छोटा संदेश बोलें।" : "Try a shorter request.");
    phrase.value = text;
    form.elements.consent.checked = false;
    finish(
      hindi
        ? "लिखा हुआ जाँचकर जवाब भेजें।"
        : "Check the text, then send your reply.",
    );
  }
  async function record() {
    let stream, recorder, timer;
    const controller = new AbortController();
    const release = () => stream?.getTracks().forEach((track) => track.stop());
    const session = {
      abort() {
        clearTimeout(timer);
        controller.abort();
        release();
      },
    };
    active = session;
    status.textContent = hindi
      ? "माइक की अनुमति की प्रतीक्षा…"
      : "Waiting for microphone access…";
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (active !== session) return release();
      recorder = new MediaRecorder(stream, { mimeType: format });
      const chunks = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      recorder.onerror = () => {
        if (active === session)
          finish(
            hindi
              ? "रिकॉर्डिंग विफल। माइक जाँचें।"
              : "Recording failed. Check your microphone.",
          );
      };
      recorder.onstop = async () => {
        release();
        if (active !== session) return;
        clearTimeout(timer);
        session.stop = null;
        mic.textContent = hindi ? "रद्द करें" : "Cancel";
        status.textContent = hindi ? "आवाज़ से लिख रहे हैं…" : "Transcribing…";
        timer = setTimeout(
          () => finish("Transcription timed out. Try again."),
          25000,
        );
        try {
          const response = await fetch(
            "/api/transcribe?language=" + language.value.slice(0, 2),
            {
              method: "POST",
              body: new Blob(chunks, { type: format }),
              signal: controller.signal,
            },
          );
          const data = await response.json();
          if (active !== session) return;
          if (!response.ok) return finish(data.detail);
          applyText(data.text);
        } catch {
          if (active === session)
            finish(
              "Cannot reach transcription service. Check your connection.",
            );
        }
      };
      recorder.start();
      session.stop = () => {
        if (recorder.state === "recording") recorder.stop();
      };
      timer = setTimeout(session.stop, 30000);
      mic.textContent = hindi ? "रोकें" : "Stop";
      status.textContent = hindi
        ? "रिकॉर्ड हो रहा है। पूरा होने पर रोकें।"
        : "Recording… Tap Stop when finished.";
    } catch (error) {
      if (active === session)
        finish(
          error.name === "NotAllowedError"
            ? hindi
              ? "ब्राउज़र में माइक की अनुमति दें।"
              : "Allow microphone access in your browser settings."
            : "Cannot open microphone. Check your input device.",
        );
    }
  }
  mic.onclick = () => {
    if (active) return active.stop ? active.stop() : finish();
    if (hint.disabled) return;
    const retry =
      "Speech service ended without a transcript. Try another browser or type below.";
    document.getElementById("feedback").textContent = "";
    language.disabled =
      phrase.readOnly =
      submit.disabled =
      hint.disabled =
        true;
    mic.textContent = hindi ? "रद्द करें" : "Cancel";
    if (format) return record();
    try {
      const session = new Speech();
      active = session;
      session.lang = language.value;
      session.onresult = (event) => {
        if (session !== active) return;
        const text = event.results[0][0].transcript.trim();
        applyText(text);
      };
      session.onerror = ({ error }) => {
        if (session !== active) return;
        if (error === "network")
          return finish(
            "Browser speech service unreachable. Check your network or type below.",
          );
        if (error === "audio-capture")
          return finish("Microphone unavailable. Check your input device.");
        if (error === "no-speech")
          return finish("No speech detected. Try again.");
        finish(
          error === "not-allowed" || error === "service-not-allowed"
            ? hindi
              ? "माइक की अनुमति दें या नीचे लिखें।"
              : "Microphone permission unavailable. Type below or allow access."
            : "Speech recognition failed (" + error + ").",
        );
      };
      session.onend = () => {
        if (session === active) finish(retry);
      };
      status.textContent = hindi ? "सुन रहे हैं…" : "Listening…";
      session.start();
    } catch {
      hint.disabled = false;
      finish(
        hindi
          ? "आवाज़ उपलब्ध नहीं। नीचे लिखें।"
          : "Voice unavailable. Type your request below.",
      );
    }
  };
  summary.parentElement.addEventListener("toggle", () => {
    if (!summary.parentElement.open && active) finish();
  });
  form.addEventListener("reset", () => finish());
  window.addEventListener("pagehide", () => {
    if (active) finish();
  });
}
