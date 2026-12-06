import { useCallback, useEffect, useRef, useState } from "react";

interface BrowserSpeechRecognition extends EventTarget {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  start: () => void;
  stop: () => void;
  abort: () => void;
  onresult: ((ev: SpeechRecognitionEventLike) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  onend: (() => void) | null;
}

interface SpeechRecognitionEventLike {
  results: {
    length: number;
    [idx: number]: {
      isFinal: boolean;
      0: { transcript: string };
    };
  };
}

type SpeechCtor = new () => BrowserSpeechRecognition;

function getSpeechRecognitionCtor(): SpeechCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: SpeechCtor;
    webkitSpeechRecognition?: SpeechCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

export type VoiceCaptureMode = "browser" | "audio_upload";

interface UseVoiceAgentOptions {
  onTranscriptReady: (text: string) => void;
  onAudioClipReady: (blob: Blob) => void;
}

export function useVoiceAgent({
  onTranscriptReady,
  onAudioClipReady,
}: UseVoiceAgentOptions) {
  const hasSpeechApi = getSpeechRecognitionCtor() !== null;
  const hasMediaRecorder =
    typeof window !== "undefined" &&
    typeof navigator !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia &&
    typeof MediaRecorder !== "undefined";
  const hasTTS =
    typeof window !== "undefined" && "speechSynthesis" in window;

  const [captureMode, setCaptureMode] = useState<VoiceCaptureMode>(
    hasSpeechApi ? "browser" : "audio_upload"
  );
  const [listening, setListening] = useState(false);
  const [interimText, setInterimText] = useState("");
  const [voiceReplyEnabled, setVoiceReplyEnabled] = useState(true);
  const [voiceError, setVoiceError] = useState<string | null>(null);

  const recognitionRef = useRef<BrowserSpeechRecognition | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);

  const stopSpeaking = useCallback(() => {
    if (hasTTS) {
      window.speechSynthesis.cancel();
    }
  }, [hasTTS]);

  const speak = useCallback(
    (rawText: string) => {
      if (!hasTTS || !voiceReplyEnabled) return;
      const clean = rawText
        .replace(/[•*`#]/g, "")
        .replace(/₹/g, "rupees ")
        .replace(/\n+/g, ". ")
        .trim();
      if (!clean) return;

      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(clean);
      utter.rate = 1.0;
      utter.pitch = 0.96;

      const voices = window.speechSynthesis.getVoices();
      const maleHints = [
        "prabhat",
        "ryan",
        "george",
        "daniel",
        "oliver",
        "arthur",
        "rishi",
        "guy",
        "andrew",
        "brian",
        "christopher",
        "ravi",
        "david",
        "mark",
        "uk english male",
        "male",
      ];
      const femaleHints = [
        "neerja",
        "heera",
        "zira",
        "sonia",
        "libby",
        "maisie",
        "hazel",
        "susan",
        "samantha",
        "victoria",
        "karen",
        "aria",
        "jenny",
        "natasha",
        "clara",
        "ava",
        "emma",
        "uk english female",
        "female",
      ];

      const scoreVoice = (v: SpeechSynthesisVoice): number => {
        const name = v.name.toLowerCase();
        const lang = v.lang.toLowerCase();
        if (!lang.startsWith("en")) return -999;
        let score = 0;
        if (name.includes("natural") || name.includes("neural") || name.includes("online")) score += 50;
        if (name.includes("google")) score += 40;
        if (lang.includes("en-in")) score += 20;
        else if (lang.includes("en-gb")) score += 15;
        if (maleHints.some((h) => name.includes(h))) score += 60;
        if (femaleHints.some((h) => name.includes(h))) score -= 80;
        if (name.includes("microsoft david") || name.includes("microsoft ravi")) score -= 25;
        return score;
      };

      const ranked = [...voices]
        .filter((v) => scoreVoice(v) > -999)
        .sort((a, b) => scoreVoice(b) - scoreVoice(a));

      if (ranked[0]) {
        utter.voice = ranked[0];
        utter.lang = ranked[0].lang;
      } else {
        utter.lang = "en-IN";
      }
      window.speechSynthesis.speak(utter);
    },
    [hasTTS, voiceReplyEnabled]
  );

  useEffect(() => {
    if (!hasTTS) return;
    window.speechSynthesis.getVoices();
  }, [hasTTS]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore already stopped
      }
    }
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    setListening(false);
  }, []);

  const startListening = useCallback(async () => {
    setVoiceError(null);
    stopSpeaking();

    if (typeof window !== "undefined" && !window.isSecureContext) {
      setVoiceError(
        "Phone browsers block the microphone on plain http:// links. Open via your HTTPS Cloud Run URL (or type a command below)."
      );
      return;
    }

    if (captureMode === "browser" && hasSpeechApi) {
      const Ctor = getSpeechRecognitionCtor();
      if (!Ctor) return;
      const rec = new Ctor();
      rec.lang = "en-IN";
      rec.interimResults = true;
      rec.continuous = false;
      rec.maxAlternatives = 1;

      let latestFinal = "";
      rec.onresult = (event) => {
        let interim = "";
        for (let i = 0; i < event.results.length; i += 1) {
          const res = event.results[i];
          const text = res[0]?.transcript ?? "";
          if (res.isFinal) {
            latestFinal += ` ${text}`;
          } else {
            interim += ` ${text}`;
          }
        }
        setInterimText((latestFinal || interim).trim());
      };

      rec.onerror = (ev) => {
        if (ev.error !== "aborted") {
          setVoiceError(
            ev.error === "not-allowed"
              ? "Microphone permission denied."
              : `Voice error: ${ev.error}`
          );
        }
        setListening(false);
      };

      rec.onend = () => {
        setListening(false);
        const finalClean = latestFinal.trim();
        setInterimText("");
        if (finalClean) {
          onTranscriptReady(finalClean);
        }
      };

      recognitionRef.current = rec;
      setInterimText("");
      setListening(true);
      try {
        rec.start();
      } catch {
        setListening(false);
        setVoiceError(
          "Could not start browser speech recognition. Try switching to Audio Clip mode or type below."
        );
      }
      return;
    }

    if (!hasMediaRecorder) {
      setVoiceError("Microphone recording is not supported in this browser.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];
      const recorder = new MediaRecorder(stream);
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || "audio/webm",
        });
        stream.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
        setListening(false);
        setInterimText("");
        if (blob.size > 0) {
          onAudioClipReady(blob);
        }
      };
      recorderRef.current = recorder;
      setInterimText("Recording audio clip... tap stop when done");
      setListening(true);
      recorder.start();
    } catch {
      setVoiceError("Could not access microphone. Please allow mic permission.");
      setListening(false);
    }
  }, [
    captureMode,
    hasMediaRecorder,
    hasSpeechApi,
    onAudioClipReady,
    onTranscriptReady,
    stopSpeaking,
  ]);

  useEffect(() => {
    return () => {
      stopListening();
      stopSpeaking();
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, [stopListening, stopSpeaking]);

  return {
    hasSpeechApi,
    hasMediaRecorder,
    hasTTS,
    captureMode,
    setCaptureMode,
    listening,
    interimText,
    voiceReplyEnabled,
    setVoiceReplyEnabled,
    voiceError,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  };
}
