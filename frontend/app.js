(() => {
  const STORAGE_SESSION_KEY = "kisanvoice_session_id";
  const STORAGE_LANG_KEY = "kisanvoice_language";
  const STORAGE_CONVERSATIONS_KEY = "kisanvoice_conversations_v1";
  const MAX_STORED_CONVERSATIONS = 25;

  const SPEECH_SYNTHESIS_RATE = 1.08;
  const SPEECH_SYNTHESIS_PITCH = 1.0;
  const AUDIO_PLAYBACK_RATE = 1.08;
  const MAX_IMAGE_BYTES = 5 * 1024 * 1024;

  // Voice Activity Detection (VAD) tuning for rural speech & natural pauses
  const VAD_CALIBRATION_MS = 350;
  const VAD_MIN_SPEECH_RMS = 0.02;
  const VAD_SPEECH_CONFIRM_MS = 180;
  const VAD_SILENCE_STOP_MS = 1700;
  const VAD_NO_SPEECH_TIMEOUT_MS = 7000;
  const VAD_MAX_RECORDING_MS = 45000;

  const SAFETY_ENGLISH =
    "AI guidance is advisory. Verify pesticide use and dosage with your local RBK, KVK or agricultural officer.";
  const SAFETY_TELUGU =
    "AI సూచనలు ప్రాథమిక సమాచారం మాత్రమే. పురుగుమందుల వాడకం, మోతాదును స్థానిక RBK, KVK లేదా వ్యవసాయ అధికారితో నిర్ధారించుకోండి.";

  const I18N = {
    "te-IN": {
      historyBtn: "చరిత్ర",
      historyBtnTitle: "సంభాషణ చరిత్ర",
      historyTitle: "మునుపటి సంభాషణలు",
      historyEmpty: "ఇంకా సేవ్ చేసిన సంభాషణలు లేవు.",
      historyMsgsCount: "సందేశాలు",
      historyDeleteLabel: "సంభాషణ తొలగించు",
      fallbackConvTitle: "సంభాషణ",
      newChat: "కొత్త చాట్",
      newChatTitle: "కొత్త సంభాషణ ప్రారంభించండి",
      muteOnTitle: "ఆటో-స్పీక్: ఆన్",
      muteOffTitle: "ఆటో-స్పీక్: మ్యూట్",
      modeDemo: "DEMO",
      modeGemini: "Gemini AI",
      welcomeHeading: "నమస్కారం! కిసాన్‌వాయిస్ AI కి స్వాగతం",
      welcomeDescription:
        "పంటలు, చీడపీడలు, నేల, నీటి పారుదల లేదా ఏదైనా వ్యవసాయ సమస్యను మాట్లాడి, టైప్ చేసి లేదా ఫోటో జతచేసి అడగండి.",
      safetyAdvisory: SAFETY_TELUGU,
      idleLabel: "వినడానికి సిద్ధం",
      idleDetail: "మైక్రోఫోన్ నొక్కి మాట్లాడండి, టైప్ చేయండి లేదా ఫోటో జతచేయండి",
      recordingLabel: "రికార్డింగ్ అవుతోంది...",
      recordingDetail: "స్పష్టంగా మాట్లాడండి — మీరు ఆగిన 2 సెకన్లలో ఆటోమేటిక్‌గా ఆగుతుంది",
      processingLabel: "ఆలోచిస్తోంది...",
      processingDetail: "మీ ప్రశ్నకు సమాధానం సిద్ధమవుతోంది",
      processingVoiceDetail: "మీ మాటలను అర్థం చేసుకుని సమాధానం సిద్ధం చేస్తోంది",
      thinkingBubble: "సమాధానం సిద్ధమవుతోంది...",
      speakingLabel: "మాట్లాడుతోంది...",
      speakingDetail: "సమాధానం వినిపిస్తోంది — ఎప్పుడైనా ఆపవచ్చు",
      speakingInLang: "తెలుగులో వినిపిస్తోంది",
      speakingOtherLang: "ఆంగ్లంలో వినిపిస్తోంది",
      preparingAudio: "వాయిస్ ఆడియో సిద్ధమవుతోంది...",
      errorLabel: "దృష్టి అవసరం",
      errorDetail: "వాయిస్ ప్రక్రియ పూర్తి కాలేదు. మళ్లీ ప్రయత్నించండి.",
      listen: "వినండి",
      stop: "ఆపండి",
      stopAudio: "ఆడియో ఆపండి",
      retryAudio: "మళ్లీ వినండి",
      typeBtn: "టైప్",
      replay: "మళ్లీ వినండి",
      send: "పంపండి",
      listeningBadge: "వింటోంది",
      inputPlaceholder: "మీ పంట లేదా వ్యవసాయ సమస్యను ఇక్కడ రాయండి...",
      micHintIdle: "మాట్లాడటానికి మైక్రోఫోన్ నొక్కండి",
      micHintRec: "వింటోంది... మాట్లాడటం ఆపితే ఆటోమేటిక్‌గా పంపుతుంది",
      micHintProc: "మీ ప్రశ్నను పరిశీలిస్తోంది...",
      micHintSpeak: "సమాధానం వినిపిస్తోంది... ఎప్పుడైనా ఆపండి",
      attachPhotoTitle: "పంట ఫోటో జతచేయండి లేదా తీయండి",
      removePhotoLabel: "ఫోటో తొలగించు",
      photoAttachedTitle: "పంట ఫోటో జతచేయబడింది",
      photoAttachedHint: "మీ ప్రశ్నను మాట్లాడండి లేదా టైప్ చేసి పంపండి",
      farmerLabel: "రైతు (మీరు)",
      aiLabel: "కిసాన్‌వాయిస్ AI",
      sourceVoice: "వాయిస్",
      sourceText: "టెక్స్ట్",
      sourcePhoto: "ఫోటో",
      photoAttachedBadge: "ఫోటో జతచేయబడింది",
      referencesHeading: "ఉపయోగకరమైన వ్యవసాయ సమాచారం & వీడియోలు:",
      refVideo: "వీడియో",
      refGuide: "గైడ్",
      errMicUnavailable:
        "ఈ బ్రౌజర్‌లో మైక్రోఫోన్ రికార్డింగ్ అందుబాటులో లేదు (localhost లేదా HTTPS అవసరం). క్రింద టైప్ చేసి అడగండి.",
      errMicDenied:
        "మైక్రోఫోన్ అనుమతి నిరాకరించబడింది. బ్రౌజర్ సెట్టింగ్స్‌లో అనుమతి ఇవ్వండి లేదా క్రింద టైప్ చేయండి.",
      errMicDevice:
        "మైక్రోఫోన్ పనిచేయడం లేదు. కనెక్షన్ తనిఖీ చేయండి లేదా క్రింద టైప్ చేయండి.",
      errNoSpeechDetected:
        "మాటలు వినిపించలేదు. మైక్రోఫోన్ నొక్కి స్పష్టంగా మాట్లాడి మళ్లీ ప్రయత్నించండి.",
      errRecShort:
        "రికార్డింగ్ చాలా చిన్నది. మైక్రోఫోన్ నొక్కి కనీసం 1 సెకను స్పష్టంగా మాట్లాడి మళ్లీ ప్రయత్నించండి.",
      errRecFinish: "రికార్డింగ్ పూర్తి కాలేదు. దయచేసి మళ్లీ ప్రయత్నించండి.",
      errTranscribeFailed:
        "మీ మాటలు స్పష్టంగా గుర్తించబడలేదు. దయచేసి మైక్రోఫోన్ నొక్కి మళ్లీ మాట్లాడండి లేదా క్రింద టైప్ చేయండి.",
      errNetwork: "నెట్‌వర్క్ లోపం. దయచేసి మళ్లీ ప్రయత్నించండి.",
      errInvalidPhoto: "దయచేసి JPG, PNG లేదా WebP పంట ఫోటోను ఎంచుకోండి.",
      errPhotoLarge: "ఫోటో పరిమాణం 5 MB కంటే తక్కువగా ఉండాలి.",
      errAudioPlayback:
        "వాయిస్ ప్లే చేయలేకపోయింది. మళ్లీ వినడానికి 'మళ్లీ వినండి' నొక్కండి.",
      errSpeechUnavailable:
        "ఈ బ్రౌజర్‌లో వాయిస్ ప్లేబ్యాక్ అందుబాటులో లేదు. పై టెక్స్ట్ చదవండి లేదా 'మళ్లీ వినండి' నొక్కండి.",
      errNoTeluguVoice:
        "ఈ బ్రౌజర్‌లో తెలుగు వాయిస్ ఇన్‌స్టాల్ కాలేదు. సమాధానం టెక్స్ట్‌గా ఉంది. తెలుగు వాయిస్ ఇన్‌స్టాల్ చేయండి లేదా 'మళ్లీ వినండి' నొక్కి డిఫాల్ట్ వాయిస్‌తో ప్రయత్నించండి.",
      freshChatNotice: "కొత్త సంభాషణ ప్రారంభమైంది. మాట్లాడటానికి మైక్ నొక్కండి లేదా టైప్ చేయండి.",
      tabDiagnose: "రోగ నిర్ధారణ & సలహా",
      tabTracker: "చికిత్స ట్రాకర్",
      tabMetrics: "ప్రభావ గణాంకాలు",
      trackerHeading: "చికిత్స ట్రాకర్ (ఫాలో-అప్)",
      trackerSubtitle: "5-రోజుల ఫలితం & వ్యవసాయ అధికారి సలహా",
      trackerEmpty: "ఇంకా కేసులు లేవు. ముందుగా పంట సమస్యను అడగండి.",
      metricsHeading: "ప్రభావ గణాంకాలు",
      metricsSubtitle: "ధృవీకరించబడిన చికిత్స ఫలితాలు & రికవరీ రేటు",
      metricTotal: "మొత్తం కేసులు",
      metricVerified: "ధృవీకరించబడిన చికిత్సలు",
      metricRecovery: "రికవరీ సక్సెస్ రేటు",
      metricEscalated: "అధికారి పరిశీలన కేసులు",
      workedBtn: "పనిచేసింది ✅",
      partialBtn: "కొంత తగ్గింది ⚠️",
      notWorkedBtn: "పనిచేయలేదు ❌",
      notesPlaceholder: "5 రోజుల తర్వాత పంట స్థితి రాయండి (ఐచ్ఛికం)...",
      refreshBtn: "రిఫ్రెష్",
      caseLabel: "కేసు ఐడి",
      followupDueLabel: "తదుపరి తనిఖీ",
      verifiedStepsLabel: "ధృవీకరించబడిన 3 దశల చికిత్స:",
      safeDosageLabel: "సురక్షిత మోతాదు",
      safetyPrecautionsLabel: "భద్రతా జాగ్రత్తలు",
      escalationTitle: "రెండవ దశ సలహా & వ్యవసాయ అధికారి సూచన:",
    },
    "te-en": {
      historyBtn: "History",
      historyBtnTitle: "Conversation history",
      historyTitle: "Previous Conversations",
      historyEmpty: "No saved conversations yet.",
      historyMsgsCount: "messages",
      historyDeleteLabel: "Delete conversation",
      fallbackConvTitle: "Conversation",
      newChat: "New Chat",
      newChatTitle: "Start a new conversation",
      muteOnTitle: "Auto-speak responses: On",
      muteOffTitle: "Auto-speak responses: Muted",
      modeDemo: "DEMO",
      modeGemini: "Gemini AI",
      welcomeHeading: "నమస్కారం! Welcome to KisanVoice AI",
      welcomeDescription:
        "Describe any crop, soil, pest, irrigation, or farming problem naturally by speaking, typing, or sharing a photo.",
      safetyAdvisory: SAFETY_ENGLISH,
      idleLabel: "Ready to listen",
      idleDetail: "Tap the microphone, type, or attach a crop photo",
      recordingLabel: "Recording & Listening...",
      recordingDetail: "Speak clearly — auto-stops ~1.7s after you finish speaking",
      processingLabel: "Thinking & Processing...",
      processingDetail: "Preparing agricultural guidance",
      processingVoiceDetail: "Transcribing speech and preparing agricultural guidance",
      thinkingBubble: "Preparing advice...",
      speakingLabel: "Speaking response...",
      speakingDetail: "Playing voice guidance — tap Stop Audio anytime",
      speakingInLang: "Speaking in Telugu",
      speakingOtherLang: "Speaking in English",
      preparingAudio: "Preparing spoken audio...",
      errorLabel: "Attention needed",
      errorDetail: "Could not complete voice step. Please retry.",
      listen: "Listen",
      stop: "Stop",
      stopAudio: "Stop Audio",
      retryAudio: "Retry Audio",
      typeBtn: "Type",
      replay: "Replay",
      send: "Send",
      listeningBadge: "Listening",
      inputPlaceholder: "Describe your crop or farming problem...",
      micHintIdle: "Tap microphone to speak • మాట్లాడటానికి నొక్కండి",
      micHintRec: "Listening... Stops automatically after you pause",
      micHintProc: "Thinking & processing your question...",
      micHintSpeak: "Speaking answer... Tap Stop anytime",
      attachPhotoTitle: "Attach or capture crop photo",
      removePhotoLabel: "Remove photo",
      photoAttachedTitle: "Crop photo attached",
      photoAttachedHint: "Speak with the mic or type your question",
      farmerLabel: "Farmer (You)",
      aiLabel: "KisanVoice AI",
      sourceVoice: "Voice",
      sourceText: "Text",
      sourcePhoto: "Photo",
      photoAttachedBadge: "Photo attached",
      referencesHeading: "Helpful agricultural guides & videos:",
      refVideo: "Video",
      refGuide: "Guide",
      errMicUnavailable:
        "Microphone recording is unavailable in this browser or context (requires localhost or HTTPS). Use the text box below.",
      errMicDenied:
        "Microphone permission was denied. Enable mic access in browser settings, or type your question below.",
      errMicDevice:
        "Could not access microphone device. Check your mic connection or type your question below.",
      errNoSpeechDetected:
        "No speech was detected. Please tap the mic and speak clearly to retry.",
      errRecShort:
        "Recording was too short. Tap the mic, speak clearly for at least 1 second, and try again.",
      errRecFinish: "Could not finish recording. Please try again.",
      errTranscribeFailed:
        "Could not recognize speech from that recording. Please tap the mic and try again, or type your question below.",
      errNetwork: "Network error. Please try again.",
      errInvalidPhoto: "Please select a JPG, PNG, or WebP photo.",
      errPhotoLarge: "Photo is too large (max 5 MB). Please choose a smaller image.",
      errAudioPlayback:
        "Could not play voice audio automatically. Tap Retry Audio to listen.",
      errSpeechUnavailable:
        "Voice playback could not start in this browser. Read the answer above or tap Retry Audio.",
      errNoTeluguVoice:
        "No Telugu system voice is installed. The written reply is still available; install a Telugu voice or tap Retry Audio to try the browser's default voice.",
      freshChatNotice: "Started a fresh conversation. Tap the mic, type, or attach a photo.",
      tabDiagnose: "Diagnose & Advice",
      tabTracker: "Treatment Tracker",
      tabMetrics: "Impact Metrics",
      trackerHeading: "Treatment Tracker (Follow-ups)",
      trackerSubtitle: "5-day outcome check-ins & automatic officer escalation",
      trackerEmpty: "No tracked crop cases yet. Diagnose a crop question first to create a Case ID.",
      metricsHeading: "Impact Metrics",
      metricsSubtitle: "Verified treatment outcomes & recovery effectiveness",
      metricTotal: "Total Cases Diagnosed",
      metricVerified: "Treatments Verified",
      metricRecovery: "Recovery Success Rate",
      metricEscalated: "Escalated Cases",
      workedBtn: "Worked ✅",
      partialBtn: "Partial ⚠️",
      notWorkedBtn: "Not Worked ❌",
      notesPlaceholder: "Optional notes on crop recovery after 5 days...",
      refreshBtn: "Refresh",
      caseLabel: "Case ID",
      followupDueLabel: "5-Day Check-in",
      verifiedStepsLabel: "Verified 3-Step Treatment Plan:",
      safeDosageLabel: "Safe Dosage",
      safetyPrecautionsLabel: "Safety Precautions",
      escalationTitle: "Second-Line Guidance & Local Officer Escalation:",
    },
    "en-IN": {
      historyBtn: "History",
      historyBtnTitle: "Conversation history",
      historyTitle: "Previous Conversations",
      historyEmpty: "No saved conversations yet.",
      historyMsgsCount: "messages",
      historyDeleteLabel: "Delete conversation",
      fallbackConvTitle: "Conversation",
      newChat: "New Chat",
      newChatTitle: "Start a new conversation",
      muteOnTitle: "Auto-speak responses: On",
      muteOffTitle: "Auto-speak responses: Muted",
      modeDemo: "DEMO",
      modeGemini: "Gemini AI",
      welcomeHeading: "Namaste! Welcome to KisanVoice AI",
      welcomeDescription:
        "Describe any crop, soil, pest, irrigation, or farming problem naturally by speaking, typing, or sharing a photo.",
      safetyAdvisory: SAFETY_ENGLISH,
      idleLabel: "Ready to listen",
      idleDetail: "Tap the microphone, type, or attach a crop photo",
      recordingLabel: "Recording & Listening...",
      recordingDetail: "Speak clearly — auto-stops ~1.7s after you finish speaking",
      processingLabel: "Thinking & Processing...",
      processingDetail: "Preparing agricultural guidance",
      processingVoiceDetail: "Transcribing speech and preparing agricultural guidance",
      thinkingBubble: "Preparing advice...",
      speakingLabel: "Speaking response...",
      speakingDetail: "Playing voice guidance — tap Stop Audio anytime",
      speakingInLang: "Speaking in Telugu",
      speakingOtherLang: "Speaking in English",
      preparingAudio: "Preparing spoken audio...",
      errorLabel: "Attention needed",
      errorDetail: "Could not complete voice step. Please retry.",
      listen: "Listen",
      stop: "Stop",
      stopAudio: "Stop Audio",
      retryAudio: "Retry Audio",
      typeBtn: "Type",
      replay: "Replay",
      send: "Send",
      listeningBadge: "Listening",
      inputPlaceholder: "Describe your crop or farming problem...",
      micHintIdle: "Tap microphone to speak",
      micHintRec: "Listening... Stops automatically after you pause",
      micHintProc: "Thinking & processing your question...",
      micHintSpeak: "Speaking answer... Tap Stop anytime",
      attachPhotoTitle: "Attach or capture crop photo",
      removePhotoLabel: "Remove photo",
      photoAttachedTitle: "Crop photo attached",
      photoAttachedHint: "Speak with the mic or type your question",
      farmerLabel: "Farmer (You)",
      aiLabel: "KisanVoice AI",
      sourceVoice: "Voice",
      sourceText: "Text",
      sourcePhoto: "Photo",
      photoAttachedBadge: "Photo attached",
      referencesHeading: "Helpful agricultural guides & videos:",
      refVideo: "Video",
      refGuide: "Guide",
      errMicUnavailable:
        "Microphone recording is unavailable in this browser or context (requires localhost or HTTPS). Use the text box below.",
      errMicDenied:
        "Microphone permission was denied. Enable mic access in browser settings, or type your question below.",
      errMicDevice:
        "Could not access microphone device. Check your mic connection or type your question below.",
      errNoSpeechDetected:
        "No speech was detected. Please tap the mic and speak clearly to retry.",
      errRecShort:
        "Recording was too short. Tap the mic, speak clearly for at least 1 second, and try again.",
      errRecFinish: "Could not finish recording. Please try again.",
      errTranscribeFailed:
        "Could not recognize speech from that recording. Please tap the mic and try again, or type your question below.",
      errNetwork: "Network error. Please try again.",
      errInvalidPhoto: "Please select a JPG, PNG, or WebP photo.",
      errPhotoLarge: "Photo is too large (max 5 MB). Please choose a smaller image.",
      errAudioPlayback:
        "Could not play voice audio automatically. Tap Retry Audio to listen.",
      errSpeechUnavailable:
        "Voice playback could not start in this browser. Read the answer above or tap Retry Audio.",
      errNoTeluguVoice:
        "No Telugu system voice is installed. The written reply is still available; install a Telugu voice or tap Retry Audio to try the browser's default voice.",
      freshChatNotice: "Started a fresh conversation. Tap the mic, type, or attach a photo.",
      tabDiagnose: "Diagnose & Advice",
      tabTracker: "Treatment Tracker",
      tabMetrics: "Impact Metrics",
      trackerHeading: "Treatment Tracker (Follow-ups)",
      trackerSubtitle: "5-day outcome check-ins & automatic officer escalation",
      trackerEmpty: "No tracked crop cases yet. Diagnose a crop question first to create a Case ID.",
      metricsHeading: "Impact Metrics",
      metricsSubtitle: "Verified treatment outcomes & recovery effectiveness",
      metricTotal: "Total Cases Diagnosed",
      metricVerified: "Treatments Verified",
      metricRecovery: "Recovery Success Rate",
      metricEscalated: "Escalated Cases",
      workedBtn: "Worked ✅",
      partialBtn: "Partial ⚠️",
      notWorkedBtn: "Not Worked ❌",
      notesPlaceholder: "Optional notes on crop recovery after 5 days...",
      refreshBtn: "Refresh",
      caseLabel: "Case ID",
      followupDueLabel: "5-Day Check-in",
      verifiedStepsLabel: "Verified 3-Step Treatment Plan:",
      safeDosageLabel: "Safe Dosage",
      safetyPrecautionsLabel: "Safety Precautions",
      escalationTitle: "Second-Line Guidance & Local Officer Escalation:",
    },
  };

  const els = {
    tabDiagnoseBtn: document.getElementById("tabDiagnoseBtn"),
    tabTrackerBtn: document.getElementById("tabTrackerBtn"),
    tabMetricsBtn: document.getElementById("tabMetricsBtn"),
    tabDiagnoseLabel: document.getElementById("tabDiagnoseLabel"),
    tabTrackerLabel: document.getElementById("tabTrackerLabel"),
    tabMetricsLabel: document.getElementById("tabMetricsLabel"),
    trackerPendingBadge: document.getElementById("trackerPendingBadge"),
    trackerView: document.getElementById("trackerView"),
    metricsView: document.getElementById("metricsView"),
    voiceDock: document.getElementById("voiceDock"),
    refreshTrackerBtn: document.getElementById("refreshTrackerBtn"),
    refreshMetricsBtn: document.getElementById("refreshMetricsBtn"),
    trackerHeading: document.getElementById("trackerHeading"),
    trackerSubtitle: document.getElementById("trackerSubtitle"),
    trackerEmptyState: document.getElementById("trackerEmptyState"),
    trackerEmptyText: document.getElementById("trackerEmptyText"),
    trackerCaseList: document.getElementById("trackerCaseList"),
    metricsHeading: document.getElementById("metricsHeading"),
    metricsSubtitle: document.getElementById("metricsSubtitle"),
    metricTotalLabel: document.getElementById("metricTotalLabel"),
    metricVerifiedLabel: document.getElementById("metricVerifiedLabel"),
    metricRecoveryLabel: document.getElementById("metricRecoveryLabel"),
    metricEscalatedLabel: document.getElementById("metricEscalatedLabel"),
    metricTotalCases: document.getElementById("metricTotalCases"),
    metricVerifiedCases: document.getElementById("metricVerifiedCases"),
    metricRecoveryRate: document.getElementById("metricRecoveryRate"),
    metricEscalatedCases: document.getElementById("metricEscalatedCases"),
    metricsHealthBar: document.getElementById("metricsHealthBar"),
    metricsBreakdownCard: document.getElementById("metricsBreakdownCard"),
    modeBadge: document.getElementById("modeBadge"),
    muteToggleBtn: document.getElementById("muteToggleBtn"),
    speakerOnIcon: document.getElementById("speakerOnIcon"),
    speakerOffIcon: document.getElementById("speakerOffIcon"),
    historyBtn: document.getElementById("historyBtn"),
    newChatBtn: document.getElementById("newChatBtn"),
    langPills: Array.from(document.querySelectorAll(".lang-pill")),
    statusBanner: document.getElementById("statusBanner"),
    statusDot: document.querySelector(".status-dot"),
    statusSpinner: document.querySelector(".status-spinner"),
    statusLabel: document.getElementById("statusLabel"),
    statusDetail: document.getElementById("statusDetail"),
    audioMeter: document.getElementById("audioMeter"),
    meterBars: Array.from(document.querySelectorAll("#audioMeter span")),
    speakWaves: document.getElementById("speakWaves"),
    recordingTimer: document.getElementById("recordingTimer"),
    stopSpeakingBtn: document.getElementById("stopSpeakingBtn"),
    noticeBanner: document.getElementById("noticeBanner"),
    noticeText: document.getElementById("noticeText"),
    retryAudioBtn: document.getElementById("retryAudioBtn"),
    dismissNoticeBtn: document.getElementById("dismissNoticeBtn"),
    historyPanel: document.getElementById("historyPanel"),
    historyTitle: document.getElementById("historyTitle"),
    historyList: document.getElementById("historyList"),
    closeHistoryBtn: document.getElementById("closeHistoryBtn"),
    liveTranscriptBox: document.getElementById("liveTranscriptBox"),
    liveBadge: document.getElementById("liveBadge"),
    liveTranscriptText: document.getElementById("liveTranscriptText"),
    chatContainer: document.getElementById("chatContainer"),
    emptyState: document.getElementById("emptyState"),
    welcomeHeading: document.getElementById("welcomeHeading"),
    welcomeDescription: document.getElementById("welcomeDescription"),
    welcomeSafetyNote: document.getElementById("welcomeSafetyNote"),
    messageList: document.getElementById("messageList"),
    answerSafetyNote: document.getElementById("answerSafetyNote"),
    photoPreviewBar: document.getElementById("photoPreviewBar"),
    photoPreviewImg: document.getElementById("photoPreviewImg"),
    photoPreviewTitle: document.getElementById("photoPreviewTitle"),
    photoPreviewHint: document.getElementById("photoPreviewHint"),
    removePhotoBtn: document.getElementById("removePhotoBtn"),
    textForm: document.getElementById("textForm"),
    photoInput: document.getElementById("photoInput"),
    attachPhotoBtn: document.getElementById("attachPhotoBtn"),
    textInput: document.getElementById("textInput"),
    sendTextBtn: document.getElementById("sendTextBtn"),
    toggleTextBtn: document.getElementById("toggleTextBtn"),
    toggleTextLabel: document.getElementById("toggleTextLabel"),
    micWrapper: document.querySelector(".mic-wrapper"),
    micButton: document.getElementById("micButton"),
    micIcon: document.getElementById("micIcon"),
    stopIcon: document.getElementById("stopIcon"),
    micHint: document.getElementById("micHint"),
    replayLastBtn: document.getElementById("replayLastBtn"),
    dockPlayIcon: document.getElementById("dockPlayIcon"),
    dockStopIcon: document.getElementById("dockStopIcon"),
    replayLastLabel: document.getElementById("replayLastLabel"),
  };

  function safeStorageGet(key, fallback = null) {
    try {
      return localStorage.getItem(key) ?? fallback;
    } catch {
      return fallback;
    }
  }

  function safeStorageSet(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch {
      // Ignore quota/private-browsing errors cleanly
    }
  }

  function safeStorageRemove(key) {
    try {
      localStorage.removeItem(key);
    } catch {
      // Ignore storage errors cleanly
    }
  }

  const state = {
    sessionId: safeStorageGet(STORAGE_SESSION_KEY, null),
    language: safeStorageGet(STORAGE_LANG_KEY, "te-en") || "te-en",
    backendMode: "demo",
    autoSpeak: true,
    uiState: "idle",
    isRecording: false,
    recordingToken: 0,
    recordingSubmitted: false,
    discardEmptyRecording: false,
    speechDetectedInRecording: false,
    mediaRecorder: null,
    mediaStream: null,
    audioChunks: [],
    recordedMimeType: "audio/webm",
    recognition: null,
    browserTranscript: "",
    timerInterval: null,
    recordStartMs: 0,
    audioCtx: null,
    analyserRaf: null,
    currentAudio: null,
    playerAudio: null,
    audioElementUnlocked: false,
    playingMessageId: null,
    ttsInFlightMsgId: null,
    lastAssistantPayload: null,
    lastFailedAudioMsg: null,
    audioCacheByMsgId: new Map(),
    speakTimeout: null,
    speakStartTimer: null,
    speakKeepAliveInterval: null,
    lastSynthCancelMs: 0,
    lockedVoiceNames: { "te-IN": null, "en-IN": null },
    ttsAbortController: null,
    speechRequestId: 0,
    historyMessages: [],
    activeTab: "diagnose",
    cases: [],
    metrics: null,
    healthInfo: null,
    pendingPhoto: null,
    photoUrlByMsgId: new Map(),
    thinkingEl: null,
    unlockAudioCtx: null,
  };

  function t(key) {
    const dict = I18N[state.language] || I18N["te-en"];
    return dict[key] || I18N["en-IN"][key] || "";
  }

  function scrollChatToBottom() {
    requestAnimationFrame(() => {
      els.chatContainer.scrollTop = els.chatContainer.scrollHeight;
    });
  }

  function showNotice(message, isError = false, showAudioRetry = false) {
    if (!message) return;
    els.noticeText.textContent = message;
    els.noticeBanner.classList.remove("hidden");
    els.noticeBanner.classList.toggle("notice-error", isError);
    els.retryAudioBtn.textContent = t("retryAudio");
    els.retryAudioBtn.classList.toggle("hidden", !showAudioRetry);
  }

  function hideNotice() {
    els.noticeBanner.classList.add("hidden");
    els.noticeText.textContent = "";
    els.retryAudioBtn.classList.add("hidden");
  }

  function unlockPlayerAudio() {
    try {
      if (typeof Audio === "undefined") return null;
      if (!state.playerAudio) {
        state.playerAudio = new Audio();
      }
      const audio = state.playerAudio;
      if (!state.audioElementUnlocked) {
        state.audioElementUnlocked = true;
        audio.dataset.unlocking = "1";
        audio.muted = true;
        audio.src =
          "data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA";
        const p = audio.play();
        if (p && typeof p.then === "function") {
          p.then(() => {
            if (audio.dataset.unlocking === "1") {
              delete audio.dataset.unlocking;
              audio.pause();
              try {
                audio.currentTime = 0;
              } catch {
                // Ignore seek errors on data URI
              }
              audio.muted = false;
            }
          }).catch(() => {
            delete audio.dataset.unlocking;
            audio.muted = false;
            state.audioElementUnlocked = false;
          });
        } else {
          delete audio.dataset.unlocking;
          audio.muted = false;
        }
      }
      return audio;
    } catch {
      return null;
    }
  }

  function buildAudioObjectUrl(base64Data, mimeType) {
    try {
      const binary = atob(base64Data);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i += 1) {
        bytes[i] = binary.charCodeAt(i);
      }
      const blob = new Blob([bytes], { type: mimeType || "audio/mpeg" });
      return URL.createObjectURL(blob);
    } catch {
      return `data:${mimeType || "audio/mpeg"};base64,${base64Data}`;
    }
  }

  function primeAudioPlayback() {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        if (!state.unlockAudioCtx) {
          state.unlockAudioCtx = new AudioCtx();
        }
        if (state.unlockAudioCtx.state === "suspended") {
          state.unlockAudioCtx.resume().catch(() => {});
        }
        if (!state.audioElementUnlocked && state.unlockAudioCtx.state === "running") {
          const buf = state.unlockAudioCtx.createBuffer(1, 1, 22050);
          const src = state.unlockAudioCtx.createBufferSource();
          src.buffer = buf;
          src.connect(state.unlockAudioCtx.destination);
          src.start(0);
        }
      }
      unlockPlayerAudio();
      if ("speechSynthesis" in window) {
        window.speechSynthesis.getVoices();
      }
    } catch {
      // Optional best-effort gesture unlock
    }
  }

  // ---- Persistent Multi-Conversation History (localStorage) ----

  function readStoredConversations() {
    try {
      const raw = safeStorageGet(STORAGE_CONVERSATIONS_KEY, "[]");
      const parsed = JSON.parse(raw || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  function writeStoredConversations(conversations) {
    try {
      const trimmed = conversations.slice(0, MAX_STORED_CONVERSATIONS);
      safeStorageSet(STORAGE_CONVERSATIONS_KEY, JSON.stringify(trimmed));
    } catch {
      // Ignore quota errors gracefully
    }
  }

  function sanitizeMessageForStorage(msg) {
    return {
      id: msg.id,
      role: msg.role,
      text: msg.text,
      language: msg.language,
      timestamp: msg.timestamp,
      source: msg.source || "text",
      detected_topic: msg.detected_topic || null,
      has_image: Boolean(msg.has_image),
      assistant_mode: msg.assistant_mode || null,
      router_telemetry: msg.router_telemetry || null,
      diagnosis_card: msg.diagnosis_card || null,
      references: Array.isArray(msg.references) ? msg.references : [],
    };
  }

  function deriveConversationTitle(messages) {
    const firstUser = (messages || []).find((m) => m.role === "user" && m.text);
    if (!firstUser) return t("fallbackConvTitle");
    const clean = firstUser.text.trim().replace(/\s+/g, " ");
    return clean.length > 52 ? `${clean.slice(0, 52)}…` : clean;
  }

  function saveActiveConversation(sessionId, language, messages) {
    if (!sessionId || !Array.isArray(messages) || messages.length === 0) return;
    const conversations = readStoredConversations();
    const existingIdx = conversations.findIndex((c) => c.id === sessionId);
    const nowIso = new Date().toISOString();
    const record = {
      id: sessionId,
      title: deriveConversationTitle(messages),
      language,
      createdAt: existingIdx >= 0 ? conversations[existingIdx].createdAt : nowIso,
      updatedAt: nowIso,
      messages: messages.slice(-30).map(sanitizeMessageForStorage),
    };
    if (existingIdx >= 0) {
      conversations.splice(existingIdx, 1);
    }
    conversations.unshift(record);
    writeStoredConversations(conversations);
    renderSavedConversationsList();
  }

  function formatConversationDate(isoStr) {
    try {
      return new Date(isoStr).toLocaleString([], {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return "";
    }
  }

  function renderSavedConversationsList() {
    const conversations = readStoredConversations();
    els.historyList.innerHTML = "";
    if (!conversations.length) {
      const empty = document.createElement("p");
      empty.className = "history-empty";
      empty.textContent = t("historyEmpty");
      els.historyList.appendChild(empty);
      return;
    }

    conversations.forEach((conv) => {
      const item = document.createElement("div");
      item.className = `history-item${conv.id === state.sessionId ? " active" : ""}`;

      const openBtn = document.createElement("button");
      openBtn.type = "button";
      openBtn.className = "history-open-btn";
      openBtn.addEventListener("click", () => reopenConversation(conv.id));

      const titleEl = document.createElement("span");
      titleEl.className = "history-item-title";
      titleEl.textContent = conv.title || t("fallbackConvTitle");

      const metaEl = document.createElement("span");
      metaEl.className = "history-item-meta";
      const msgCount = Array.isArray(conv.messages) ? conv.messages.length : 0;
      const langLabel =
        conv.language === "te-IN" ? "తెలుగు" : conv.language === "en-IN" ? "English" : "Tenglish";
      metaEl.textContent = `${langLabel} • ${msgCount} ${t("historyMsgsCount")} • ${formatConversationDate(conv.updatedAt)}`;

      openBtn.appendChild(titleEl);
      openBtn.appendChild(metaEl);

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "history-delete-btn";
      delBtn.setAttribute("aria-label", t("historyDeleteLabel"));
      delBtn.innerHTML = "&times;";
      delBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        deleteConversation(conv.id);
      });

      item.appendChild(openBtn);
      item.appendChild(delBtn);
      els.historyList.appendChild(item);
    });
  }

  function closeHistoryPanel() {
    els.historyPanel.classList.add("hidden");
    els.historyBtn.setAttribute("aria-expanded", "false");
  }

  function toggleHistoryPanel() {
    const isHidden = els.historyPanel.classList.toggle("hidden");
    els.historyBtn.setAttribute("aria-expanded", String(!isHidden));
    if (!isHidden) {
      renderSavedConversationsList();
    }
  }

  async function syncSessionWithBackend(sessionId, language, messages) {
    if (!sessionId || !Array.isArray(messages) || messages.length === 0) return;
    try {
      await fetch(`/api/sessions/${encodeURIComponent(sessionId)}/restore`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          language,
          messages: messages.map(sanitizeMessageForStorage),
        }),
      });
    } catch {
      // Non-fatal if offline
    }
  }

  async function reopenConversation(convId) {
    const conversations = readStoredConversations();
    const found = conversations.find((c) => c.id === convId);
    if (!found) return;

    stopCurrentSpeech();
    hideNotice();
    clearPendingPhoto(true);
    state.sessionId = found.id;
    safeStorageSet(STORAGE_SESSION_KEY, found.id);
    if (found.language && I18N[found.language]) {
      state.language = found.language;
      safeStorageSet(STORAGE_LANG_KEY, found.language);
    }
    state.lastAssistantPayload = null;
    state.lastFailedAudioMsg = null;
    state.audioCacheByMsgId.forEach((cached) => {
      if (cached && cached.ttsAudioUrl && cached.ttsAudioUrl.startsWith("blob:")) {
        URL.revokeObjectURL(cached.ttsAudioUrl);
      }
    });
    state.audioCacheByMsgId.clear();

    updateLanguageUI();
    renderHistory(found.messages || []);
    closeHistoryPanel();
    setUIState("idle");
    await syncSessionWithBackend(found.id, state.language, found.messages || []);
  }

  function deleteConversation(convId) {
    const remaining = readStoredConversations().filter((c) => c.id !== convId);
    writeStoredConversations(remaining);
    fetch(`/api/sessions/${encodeURIComponent(convId)}`, { method: "DELETE" }).catch(() => {});

    if (state.sessionId === convId) {
      state.sessionId = null;
      state.lastAssistantPayload = null;
      state.lastFailedAudioMsg = null;
      state.audioCacheByMsgId.clear();
      safeStorageRemove(STORAGE_SESSION_KEY);
      renderHistory([]);
    }
    renderSavedConversationsList();
  }

  // ---- Photo Handling ----

  function openTextDrawer(focusInput = false) {
    els.textForm.classList.remove("hidden");
    els.toggleTextBtn.setAttribute("aria-expanded", "true");
    if (focusInput) {
      els.textInput.focus();
    }
  }

  function clearPendingPhoto(revokePreview = true) {
    if (state.pendingPhoto && revokePreview && state.pendingPhoto.previewUrl) {
      URL.revokeObjectURL(state.pendingPhoto.previewUrl);
    }
    state.pendingPhoto = null;
    els.photoInput.value = "";
    els.photoPreviewBar.classList.add("hidden");
    els.photoPreviewImg.removeAttribute("src");
  }

  function compressImageIfNeeded(file) {
    return new Promise((resolve) => {
      if (typeof Image === "undefined" || typeof document === "undefined") {
        resolve({ blob: file, mimeType: file.type || "image/jpeg" });
        return;
      }
      const img = new Image();
      const objUrl = URL.createObjectURL(file);
      img.onload = () => {
        try {
          const maxDim = 1280;
          let { width, height } = img;
          if (width <= maxDim && height <= maxDim && file.size <= 900 * 1024) {
            URL.revokeObjectURL(objUrl);
            resolve({ blob: file, mimeType: file.type || "image/jpeg" });
            return;
          }
          const scale = Math.min(1, maxDim / Math.max(width, height));
          width = Math.max(1, Math.round(width * scale));
          height = Math.max(1, Math.round(height * scale));
          const canvas = document.createElement("canvas");
          canvas.width = width;
          canvas.height = height;
          const ctx = canvas.getContext("2d");
          if (!ctx) {
            URL.revokeObjectURL(objUrl);
            resolve({ blob: file, mimeType: file.type || "image/jpeg" });
            return;
          }
          ctx.drawImage(img, 0, 0, width, height);
          canvas.toBlob(
            (compressed) => {
              URL.revokeObjectURL(objUrl);
              if (compressed && compressed.size > 0) {
                resolve({ blob: compressed, mimeType: "image/jpeg" });
              } else {
                resolve({ blob: file, mimeType: file.type || "image/jpeg" });
              }
            },
            "image/jpeg",
            0.84
          );
        } catch {
          URL.revokeObjectURL(objUrl);
          resolve({ blob: file, mimeType: file.type || "image/jpeg" });
        }
      };
      img.onerror = () => {
        URL.revokeObjectURL(objUrl);
        resolve({ blob: file, mimeType: file.type || "image/jpeg" });
      };
      img.src = objUrl;
    });
  }

  async function handlePhotoSelected(file) {
    if (!file) return;
    const rawMime = (file.type || "").toLowerCase();
    const allowed = ["image/jpeg", "image/jpg", "image/png", "image/webp"];
    if (!allowed.includes(rawMime)) {
      showNotice(t("errInvalidPhoto"), true);
      els.photoInput.value = "";
      return;
    }

    hideNotice();
    const processed = await compressImageIfNeeded(file);
    if (processed.blob.size > MAX_IMAGE_BYTES) {
      showNotice(t("errPhotoLarge"), true);
      els.photoInput.value = "";
      return;
    }

    clearPendingPhoto(true);
    const previewUrl = URL.createObjectURL(processed.blob);
    state.pendingPhoto = {
      blob: processed.blob,
      mimeType: processed.mimeType === "image/jpg" ? "image/jpeg" : processed.mimeType,
      previewUrl,
    };
    els.photoPreviewImg.src = previewUrl;
    els.photoPreviewTitle.textContent = t("photoAttachedTitle");
    els.photoPreviewHint.textContent = t("photoAttachedHint");
    els.photoPreviewBar.classList.remove("hidden");
  }

  // ---- UI State & Thinking Indicator ----

  function showThinkingBubble() {
    removeThinkingBubble();
    els.emptyState.classList.add("hidden");
    const bubble = document.createElement("article");
    bubble.className = "message-card assistant thinking-card";
    bubble.setAttribute("aria-live", "polite");
    bubble.innerHTML = `
      <span class="typing-dots" aria-hidden="true"><span></span><span></span><span></span></span>
      <span class="thinking-label"></span>
    `;
    bubble.querySelector(".thinking-label").textContent = t("thinkingBubble");
    els.messageList.appendChild(bubble);
    state.thinkingEl = bubble;
    scrollChatToBottom();
  }

  function removeThinkingBubble() {
    if (state.thinkingEl && state.thinkingEl.parentNode) {
      state.thinkingEl.parentNode.removeChild(state.thinkingEl);
    }
    state.thinkingEl = null;
  }

  function updatePlayingButtonStates() {
    const isSpeaking = state.uiState === "speaking";
    const buttons = els.messageList.querySelectorAll(".play-audio-btn");
    buttons.forEach((btn) => {
      const active = isSpeaking && btn.dataset.msgId === state.playingMessageId;
      btn.classList.toggle("is-playing", active);
      const iconSvg = active
        ? `<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>`
        : `<svg viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"/></svg>`;
      btn.innerHTML = `${iconSvg}<span></span>`;
      btn.querySelector("span").textContent = active ? t("stop") : t("listen");
    });

    const hasLast = Boolean(
      (state.lastAssistantPayload && state.lastAssistantPayload.audio_base64) ||
        state.historyMessages.some((m) => m.role === "assistant")
    );
    els.replayLastBtn.disabled = !hasLast && !isSpeaking;
    els.replayLastBtn.classList.toggle("is-stop-mode", isSpeaking);
    els.dockPlayIcon.classList.toggle("hidden", isSpeaking);
    els.dockStopIcon.classList.toggle("hidden", !isSpeaking);
    els.replayLastLabel.textContent = isSpeaking ? t("stop") : t("replay");
    els.replayLastBtn.title = isSpeaking ? t("stopAudio") : t("replay");
  }

  function getStateCopy(nextState) {
    const map = {
      idle: { label: t("idleLabel"), detail: t("idleDetail") },
      recording: { label: t("recordingLabel"), detail: t("recordingDetail") },
      processing: { label: t("processingLabel"), detail: t("processingDetail") },
      speaking: { label: t("speakingLabel"), detail: t("speakingDetail") },
      error: { label: t("errorLabel"), detail: t("errorDetail") },
    };
    return map[nextState] || map.idle;
  }

  function setUIState(nextState, customDetail) {
    state.uiState = nextState;
    els.statusBanner.className = `status-banner state-${nextState}`;
    const copy = getStateCopy(nextState);
    els.statusLabel.textContent = copy.label;
    els.statusDetail.textContent = customDetail || copy.detail;

    const isRec = nextState === "recording";
    const isProc = nextState === "processing";
    const isSpeak = nextState === "speaking";

    els.statusDot.classList.toggle("hidden", isProc);
    els.statusSpinner.classList.toggle("hidden", !isProc);

    els.micButton.classList.toggle("recording", isRec);
    els.micButton.classList.toggle("processing", isProc);
    els.micWrapper.classList.toggle("recording", isRec);
    els.micButton.disabled = isProc;
    els.micButton.setAttribute("aria-pressed", String(isRec));
    els.micButton.setAttribute("aria-label", isRec ? t("stop") : t("micHintIdle"));

    els.micIcon.classList.toggle("hidden", isRec);
    els.stopIcon.classList.toggle("hidden", !isRec);
    els.audioMeter.classList.toggle("hidden", !isRec);
    els.speakWaves.classList.toggle("hidden", !isSpeak);
    els.recordingTimer.classList.toggle("hidden", !isRec);
    els.stopSpeakingBtn.classList.toggle("hidden", !isSpeak);

    if (isRec) {
      els.micHint.textContent = t("micHintRec");
    } else if (isProc) {
      els.micHint.textContent = t("micHintProc");
    } else if (isSpeak) {
      els.micHint.textContent = t("micHintSpeak");
    } else {
      els.micHint.textContent = t("micHintIdle");
    }

    updatePlayingButtonStates();
  }

  function updateLanguageUI() {
    els.langPills.forEach((btn) => {
      const isSelected = btn.dataset.lang === state.language;
      btn.classList.toggle("active", isSelected);
      btn.setAttribute("aria-pressed", String(isSelected));
    });

    els.historyBtn.textContent = t("historyBtn");
    els.historyBtn.title = t("historyBtnTitle");
    els.historyTitle.textContent = t("historyTitle");
    els.newChatBtn.textContent = t("newChat");
    els.newChatBtn.title = t("newChatTitle");
    els.muteToggleBtn.title = state.autoSpeak ? t("muteOnTitle") : t("muteOffTitle");
    els.stopSpeakingBtn.textContent = t("stopAudio");
    els.retryAudioBtn.textContent = t("retryAudio");
    els.liveBadge.textContent = t("listeningBadge");
    els.welcomeHeading.textContent = t("welcomeHeading");
    els.welcomeDescription.textContent = t("welcomeDescription");
    els.welcomeSafetyNote.textContent = t("safetyAdvisory");
    els.answerSafetyNote.textContent = t("safetyAdvisory");
    els.textInput.placeholder = t("inputPlaceholder");
    els.sendTextBtn.textContent = t("send");
    els.toggleTextLabel.textContent = t("typeBtn");
    els.attachPhotoBtn.title = t("attachPhotoTitle");
    els.attachPhotoBtn.setAttribute("aria-label", t("attachPhotoTitle"));
    els.removePhotoBtn.setAttribute("aria-label", t("removePhotoLabel"));
    els.photoPreviewTitle.textContent = t("photoAttachedTitle");
    els.photoPreviewHint.textContent = t("photoAttachedHint");
    if (els.tabDiagnoseLabel) els.tabDiagnoseLabel.textContent = t("tabDiagnose");
    if (els.tabTrackerLabel) els.tabTrackerLabel.textContent = t("tabTracker");
    if (els.tabMetricsLabel) els.tabMetricsLabel.textContent = t("tabMetrics");
    if (els.trackerHeading) els.trackerHeading.textContent = t("trackerHeading");
    if (els.trackerSubtitle) els.trackerSubtitle.textContent = t("trackerSubtitle");
    if (els.trackerEmptyText) els.trackerEmptyText.textContent = t("trackerEmpty");
    if (els.metricsHeading) els.metricsHeading.textContent = t("metricsHeading");
    if (els.metricsSubtitle) els.metricsSubtitle.textContent = t("metricsSubtitle");
    if (els.metricTotalLabel) els.metricTotalLabel.textContent = t("metricTotal");
    if (els.metricVerifiedLabel) els.metricVerifiedLabel.textContent = t("metricVerified");
    if (els.metricRecoveryLabel) els.metricRecoveryLabel.textContent = t("metricRecovery");
    if (els.metricEscalatedLabel) els.metricEscalatedLabel.textContent = t("metricEscalated");
    if (els.refreshTrackerBtn) els.refreshTrackerBtn.textContent = t("refreshBtn");
    if (els.refreshMetricsBtn) els.refreshMetricsBtn.textContent = t("refreshBtn");
    updateModeBadge(state.backendMode);
    renderSavedConversationsList();
    renderTracker();
    renderMetrics();

    if (state.uiState === "idle") {
      setUIState("idle");
    } else {
      updatePlayingButtonStates();
    }

    if (state.historyMessages.length > 0) {
      renderHistory(state.historyMessages);
    }
  }

  // ---- Consistent Voice Selection & Reliable Audio Playback ----

  function clearSpeechTimers() {
    if (state.speakStartTimer) {
      clearTimeout(state.speakStartTimer);
      state.speakStartTimer = null;
    }
    if (state.speakKeepAliveInterval) {
      clearInterval(state.speakKeepAliveInterval);
      state.speakKeepAliveInterval = null;
    }
    if (state.speakTimeout) {
      clearTimeout(state.speakTimeout);
      state.speakTimeout = null;
    }
  }

  function stopCurrentSpeech() {
    state.speechRequestId += 1;
    state.ttsInFlightMsgId = null;
    clearSpeechTimers();
    if (state.ttsAbortController) {
      state.ttsAbortController.abort();
      state.ttsAbortController = null;
    }
    if (state.currentAudio) {
      state.currentAudio.onended = null;
      state.currentAudio.onerror = null;
      state.currentAudio.onloadedmetadata = null;
      state.currentAudio.pause();
      try {
        state.currentAudio.currentTime = 0;
      } catch {
        // Ignore currentTime reset errors
      }
      state.currentAudio = null;
    }
    if ("speechSynthesis" in window) {
      if (window.speechSynthesis.speaking || window.speechSynthesis.pending) {
        window.speechSynthesis.cancel();
        state.lastSynthCancelMs = Date.now();
      }
    }
    state.playingMessageId = null;
    if (state.uiState === "speaking") {
      setUIState("idle");
    } else {
      updatePlayingButtonStates();
    }
  }

  function pickBrowserVoice(ttsLang) {
    if (!("speechSynthesis" in window)) return null;
    const rawVoices = window.speechSynthesis.getVoices() || [];
    if (!rawVoices.length) return null;

    const langKey = ttsLang === "te-IN" ? "te-IN" : "en-IN";
    const voices = [...rawVoices].sort((a, b) =>
      (a.name || "").localeCompare(b.name || "")
    );

    // Return previously locked voice if still available so voice never changes randomly
    const lockedName = state.lockedVoiceNames[langKey];
    if (lockedName) {
      const stillPresent = voices.find((v) => v.name === lockedName);
      if (stillPresent) return stillPresent;
    }

    const isMaleName = (v) =>
      /\b(mohan|prabhat|ravi|mark|david|george|daniel|alex|arjun|male|man)\b/i.test(
        v.name || ""
      );

    let chosen = null;
    if (langKey === "te-IN") {
      const preferredFemaleRe = /shruti|google తెలుగు|google telugu|kalpana|geeta|female/i;
      const teExact = voices.filter((v) => (v.lang || "").toLowerCase() === "te-in");
      const tePrefix = voices.filter((v) => (v.lang || "").toLowerCase().startsWith("te"));
      const teNonMale = teExact.filter((v) => !isMaleName(v));
      const tePrefixNonMale = tePrefix.filter((v) => !isMaleName(v));

      chosen =
        teExact.find((v) => preferredFemaleRe.test(v.name || "")) ||
        teNonMale[0] ||
        tePrefix.find((v) => preferredFemaleRe.test(v.name || "")) ||
        tePrefixNonMale[0] ||
        teExact[0] ||
        tePrefix[0] ||
        null;
    } else {
      const preferredInFemaleRe = /neerja|heera|veena|google.*india|female/i;
      const preferredGlobalFemaleRe =
        /aria|jenny|zira|samantha|google us english|google uk english female|female/i;
      const enIn = voices.filter((v) => (v.lang || "").toLowerCase() === "en-in");
      const enUs = voices.filter((v) => (v.lang || "").toLowerCase() === "en-us");
      const enAll = voices.filter((v) => (v.lang || "").toLowerCase().startsWith("en"));

      const enInNonMale = enIn.filter((v) => !isMaleName(v));
      const enUsNonMale = enUs.filter((v) => !isMaleName(v));
      const enAllNonMale = enAll.filter((v) => !isMaleName(v));

      chosen =
        enIn.find((v) => preferredInFemaleRe.test(v.name || "")) ||
        enInNonMale[0] ||
        enUs.find((v) => preferredGlobalFemaleRe.test(v.name || "")) ||
        enUsNonMale[0] ||
        enAll.find((v) => preferredGlobalFemaleRe.test(v.name || "")) ||
        enAllNonMale[0] ||
        enIn[0] ||
        enUs[0] ||
        enAll[0] ||
        voices[0] ||
        null;
    }

    if (chosen) {
      state.lockedVoiceNames[langKey] = chosen.name;
    }
    return chosen;
  }

  function applyAudioPlaybackRate(audio, rate = AUDIO_PLAYBACK_RATE) {
    if (!audio || typeof audio.playbackRate !== "number") return;
    try {
      audio.defaultPlaybackRate = rate;
      audio.playbackRate = rate;
    } catch {
      // Fallback to default speed if unsupported
    }
  }

  function hasTeluguScript(text) {
    return /[\u0C00-\u0C7F]/.test(text || "");
  }

  function resolveClientTtsLanguage(text, language = state.language) {
    // Only use/require a Telugu voice when the reply contains Telugu Unicode characters.
    if (hasTeluguScript(text)) return "te-IN";
    return "en-IN";
  }

  function splitSpeechChunks(text, maxLen = 180) {
    const cleaned = String(text || "")
      .replace(/\*\*/g, "")
      .replace(/[`#]/g, "")
      .replace(/^\s*[-*]\s+/gm, "")
      .replace(/\s+/g, " ")
      .trim();
    if (!cleaned) return [];
    if (cleaned.length <= maxLen) return [cleaned];

    const sentences = cleaned.split(/(?<=[.!?।\n])\s+/);
    const chunks = [];
    let current = "";

    const pushPiece = (piece) => {
      let remaining = piece.trim();
      while (remaining.length > maxLen) {
        let cut = remaining.lastIndexOf(", ", maxLen);
        if (cut < Math.floor(maxLen * 0.4)) {
          cut = remaining.lastIndexOf("; ", maxLen);
        }
        if (cut < Math.floor(maxLen * 0.4)) {
          cut = remaining.lastIndexOf(" ", maxLen);
        }
        if (cut <= 0) cut = maxLen;
        chunks.push(remaining.slice(0, cut + 1).trim());
        remaining = remaining.slice(cut + 1).trim();
      }
      if (remaining) chunks.push(remaining);
    };

    for (const sentence of sentences) {
      const s = sentence.trim();
      if (!s) continue;
      if ((current ? `${current} ${s}` : s).length <= maxLen) {
        current = current ? `${current} ${s}` : s;
      } else {
        if (current) {
          chunks.push(current);
          current = "";
        }
        if (s.length <= maxLen) {
          current = s;
        } else {
          pushPiece(s);
        }
      }
    }
    if (current) chunks.push(current);
    return chunks.filter(Boolean);
  }

  function handleAudioFailure(msgObj, detailMessage) {
    console.warn("Audio playback unavailable:", detailMessage || "unknown_error");
    state.lastFailedAudioMsg = msgObj;
    state.playingMessageId = null;
    clearSpeechTimers();
    showNotice(detailMessage || t("errAudioPlayback"), false, Boolean(msgObj));
    if (state.uiState === "speaking") {
      setUIState("idle");
    } else {
      updatePlayingButtonStates();
    }
  }

  function speakWithBrowser(text, ttsLang, msgId = null, expectedReqId = null) {
    if (!text || !text.trim()) {
      setUIState("idle");
      return;
    }

    const resolvedLang = hasTeluguScript(text) ? ttsLang || "te-IN" : "en-IN";
    const msgObj = {
      id: msgId,
      text,
      language: state.language,
      tts_language: resolvedLang,
    };
    if (!("speechSynthesis" in window) || typeof SpeechSynthesisUtterance === "undefined") {
      console.warn("Browser window.speechSynthesis is not supported.");
      handleAudioFailure(msgObj, t("errSpeechUnavailable"));
      return;
    }

    if (expectedReqId === null) {
      stopCurrentSpeech();
      expectedReqId = state.speechRequestId;
    } else if (expectedReqId !== state.speechRequestId) {
      return;
    }

    const chunks = splitSpeechChunks(text);
    if (!chunks.length) {
      setUIState("idle");
      return;
    }

    const reqId = expectedReqId;
    state.lastFailedAudioMsg = msgObj;
    state.playingMessageId = msgId;
    setUIState(
      "speaking",
      resolvedLang === "te-IN" ? t("speakingInLang") : t("speakingOtherLang")
    );

    const startSpeechSequence = () => {
      if (reqId !== state.speechRequestId) return;

      const primaryVoice = pickBrowserVoice(resolvedLang);
      const fallbackEnVoice =
        !primaryVoice && resolvedLang === "te-IN" ? pickBrowserVoice("en-IN") : null;
      let activeVoice = primaryVoice || fallbackEnVoice;
      let activeUtteranceLang =
        activeVoice && activeVoice.lang
          ? activeVoice.lang
          : resolvedLang === "te-IN" && !primaryVoice
          ? "en-IN"
          : resolvedLang;

      if (resolvedLang === "te-IN" && !primaryVoice) {
        console.info(
          "No te-IN system voice found; falling back cleanly to browser voice:",
          activeUtteranceLang,
          activeVoice ? activeVoice.name : "default"
        );
      }

      let settled = false;
      let retriedWithDefaultVoice = false;

      const finishSuccess = () => {
        if (settled || reqId !== state.speechRequestId) return;
        settled = true;
        clearSpeechTimers();
        state.playingMessageId = null;
        if (state.uiState === "speaking") {
          setUIState("idle");
        } else {
          updatePlayingButtonStates();
        }
      };

      // Keep long Chromium utterances from pausing silently mid-speech
      if (!state.speakKeepAliveInterval) {
        state.speakKeepAliveInterval = setInterval(() => {
          if (
            "speechSynthesis" in window &&
            window.speechSynthesis.speaking &&
            !window.speechSynthesis.paused
          ) {
            window.speechSynthesis.pause();
            window.speechSynthesis.resume();
          }
        }, 9000);
      }

      state.speakTimeout = setTimeout(
        finishSuccess,
        Math.max(15000, text.length * 140)
      );

      const speakChunk = (chunkIdx) => {
        if (settled || reqId !== state.speechRequestId) return;
        if (chunkIdx >= chunks.length) {
          finishSuccess();
          return;
        }
        try {
          const utterance = new SpeechSynthesisUtterance(chunks[chunkIdx]);
          utterance.lang = activeUtteranceLang;
          utterance.rate = SPEECH_SYNTHESIS_RATE;
          utterance.pitch = SPEECH_SYNTHESIS_PITCH;
          utterance.volume = 1.0;
          if (activeVoice) {
            utterance.voice = activeVoice;
          }

          let chunkStarted = false;
          if (state.speakStartTimer) {
            clearTimeout(state.speakStartTimer);
            state.speakStartTimer = null;
          }

          utterance.onstart = () => {
            if (settled || reqId !== state.speechRequestId) return;
            chunkStarted = true;
            state.lastFailedAudioMsg = null;
            if (state.speakStartTimer) {
              clearTimeout(state.speakStartTimer);
              state.speakStartTimer = null;
            }
          };

          utterance.onend = () => {
            if (state.speakStartTimer) {
              clearTimeout(state.speakStartTimer);
              state.speakStartTimer = null;
            }
            if (settled || reqId !== state.speechRequestId) return;
            speakChunk(chunkIdx + 1);
          };

          utterance.onerror = (ev) => {
            if (state.speakStartTimer) {
              clearTimeout(state.speakStartTimer);
              state.speakStartTimer = null;
            }
            if (settled || reqId !== state.speechRequestId) return;
            const errCode = ev && ev.error ? ev.error : "";
            if (errCode === "interrupted" || errCode === "canceled") {
              settled = true;
              clearSpeechTimers();
              state.playingMessageId = null;
              if (state.uiState === "speaking") setUIState("idle");
              return;
            }
            console.warn("SpeechSynthesis error on chunk", chunkIdx, errCode, activeUtteranceLang);
            if (!retriedWithDefaultVoice) {
              retriedWithDefaultVoice = true;
              activeVoice = pickBrowserVoice("en-IN");
              activeUtteranceLang = (activeVoice && activeVoice.lang) || "en-IN";
              speakChunk(chunkIdx);
              return;
            }
            settled = true;
            handleAudioFailure(msgObj, t("errAudioPlayback"));
          };

          // Detect silent failure to start (e.g. blocked autoplay or dead synth engine)
          state.speakStartTimer = setTimeout(() => {
            if (!chunkStarted && !settled && reqId === state.speechRequestId) {
              console.warn("SpeechSynthesis start timeout on chunk", chunkIdx, activeUtteranceLang);
              settled = true;
              if ("speechSynthesis" in window) {
                window.speechSynthesis.cancel();
              }
              handleAudioFailure(msgObj, t("errAudioPlayback"));
            }
          }, chunkIdx === 0 ? 3500 : 5000);

          window.speechSynthesis.speak(utterance);
        } catch (err) {
          console.warn("SpeechSynthesis threw an exception:", err);
          settled = true;
          handleAudioFailure(msgObj, t("errSpeechUnavailable"));
        }
      };

      speakChunk(0);
    };

    const elapsedSinceCancel = Date.now() - state.lastSynthCancelMs;
    if (elapsedSinceCancel < 70) {
      setTimeout(startSpeechSequence, 70 - elapsedSinceCancel);
    } else {
      startSpeechSequence();
    }
  }

  async function playResponseAudio(payload, msgId = null, expectedReqId = null) {
    if (!payload) return;
    if (expectedReqId === null) {
      stopCurrentSpeech();
      expectedReqId = state.speechRequestId;
    } else if (expectedReqId !== state.speechRequestId) {
      return;
    }

    const reqId = expectedReqId;
    const effectiveLang =
      payload.tts_language || resolveClientTtsLanguage(payload.reply_text, state.language);
    state.playingMessageId = msgId;
    state.lastFailedAudioMsg = msgId
      ? {
          id: msgId,
          text: payload.reply_text,
          language: state.language,
          tts_language: effectiveLang,
        }
      : null;

    if (payload.audio_base64 && payload.audio_mime_type) {
      try {
        setUIState(
          "speaking",
          effectiveLang === "te-IN"
            ? t("speakingInLang")
            : t("speakingOtherLang")
        );
        if (!payload.ttsAudioUrl) {
          payload.ttsAudioUrl = buildAudioObjectUrl(
            payload.audio_base64,
            payload.audio_mime_type
          );
        }
        const audio = state.playerAudio || new Audio();
        state.playerAudio = audio;
        delete audio.dataset.unlocking;
        audio.onended = null;
        audio.onerror = null;
        audio.onloadedmetadata = null;
        audio.pause();
        audio.muted = false;
        audio.volume = 1.0;
        audio.src = payload.ttsAudioUrl;
        applyAudioPlaybackRate(audio);
        audio.onloadedmetadata = () => applyAudioPlaybackRate(audio);
        state.currentAudio = audio;
        audio.onended = () => {
          if (reqId !== state.speechRequestId) return;
          state.currentAudio = null;
          state.playingMessageId = null;
          state.lastFailedAudioMsg = null;
          if (state.uiState === "speaking") setUIState("idle");
        };
        audio.onerror = () => {
          if (reqId !== state.speechRequestId) return;
          state.currentAudio = null;
          speakWithBrowser(
            payload.reply_text,
            resolveClientTtsLanguage(payload.reply_text, state.language),
            msgId,
            reqId
          );
        };
        await audio.play();
        if (reqId !== state.speechRequestId) {
          audio.pause();
          return;
        }
        state.lastFailedAudioMsg = null;
        if (state.currentAudio === audio) {
          applyAudioPlaybackRate(audio);
        }
        return;
      } catch (err) {
        console.warn("Audio element playback fell back to browser speechSynthesis:", err);
        state.currentAudio = null;
      }
    }

    speakWithBrowser(
      payload.reply_text,
      resolveClientTtsLanguage(payload.reply_text, state.language),
      msgId,
      reqId
    );
  }

  async function replayMessage(msg) {
    if (!msg || !msg.text) return;

    if (state.uiState === "speaking" && state.playingMessageId === msg.id) {
      stopCurrentSpeech();
      return;
    }
    if (state.ttsInFlightMsgId === msg.id) {
      return;
    }

    const cached = state.audioCacheByMsgId.get(msg.id);
    if (cached && cached.audio_base64) {
      await playResponseAudio(cached, msg.id);
      return;
    }
    if (cached && cached.tts_mode === "browser") {
      speakWithBrowser(
        msg.text,
        cached.tts_language || resolveClientTtsLanguage(msg.text, state.language),
        msg.id
      );
      return;
    }

    stopCurrentSpeech();
    const reqId = state.speechRequestId;
    state.ttsInFlightMsgId = msg.id;
    const controller =
      typeof AbortController !== "undefined" ? new AbortController() : null;
    state.ttsAbortController = controller;

    try {
      state.playingMessageId = msg.id;
      setUIState("speaking", t("preparingAudio"));
      const res = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: msg.text,
          language: state.language,
        }),
        signal: controller ? controller.signal : undefined,
      });
      if (state.ttsAbortController === controller) {
        state.ttsAbortController = null;
      }
      if (reqId !== state.speechRequestId) return;
      if (!res.ok) throw new Error(`TTS request failed (${res.status})`);
      const tts = await res.json();
      if (reqId !== state.speechRequestId) return;
      const effectiveLang =
        tts.tts_language || resolveClientTtsLanguage(msg.text, state.language);
      const payload = {
        reply_text: msg.text,
        tts_language: effectiveLang,
        audio_base64: tts.audio_base64 || null,
        audio_mime_type: tts.audio_mime_type || null,
        tts_mode: tts.tts_mode || "browser",
      };
      if (payload.audio_base64 || payload.tts_mode === "browser") {
        state.audioCacheByMsgId.set(msg.id, payload);
      }
      if (payload.audio_base64) {
        state.lastAssistantPayload = payload;
      }
      await playResponseAudio(payload, msg.id, reqId);
    } catch (err) {
      if (state.ttsAbortController === controller) {
        state.ttsAbortController = null;
      }
      if (err && err.name === "AbortError") return;
      if (reqId !== state.speechRequestId) return;
      speakWithBrowser(
        msg.text,
        resolveClientTtsLanguage(msg.text, state.language),
        msg.id,
        reqId
      );
    } finally {
      if (state.ttsInFlightMsgId === msg.id) {
        state.ttsInFlightMsgId = null;
      }
    }
  }

  // ---- Conversation Rendering ----

  function formatTime(isoStr) {
    try {
      return new Date(isoStr).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return "";
    }
  }

  function getSourceLabel(source) {
    if (source === "photo") return t("sourcePhoto");
    if (source === "voice") return t("sourceVoice");
    return t("sourceText");
  }

  function renderHistory(messages) {
    state.historyMessages = Array.isArray(messages) ? messages : [];
    const hasMessages = state.historyMessages.length > 0;
    els.emptyState.classList.toggle("hidden", hasMessages);
    els.answerSafetyNote.classList.toggle("hidden", !hasMessages);
    els.messageList.innerHTML = "";

    if (!hasMessages) {
      updatePlayingButtonStates();
      return;
    }

    state.historyMessages.forEach((msg) => {
      const card = document.createElement("article");
      card.className = `message-card ${msg.role}`;

      const meta = document.createElement("div");
      meta.className = "message-meta";

      const metaLeft = document.createElement("div");
      metaLeft.className = "meta-left";

      const sender = document.createElement("span");
      sender.className = "sender-name";
      sender.textContent = msg.role === "user" ? t("farmerLabel") : t("aiLabel");
      metaLeft.appendChild(sender);

      if (msg.role === "user") {
        const badge = document.createElement("span");
        badge.className = "source-tag";
        badge.textContent = getSourceLabel(msg.source);
        metaLeft.appendChild(badge);
      } else {
        if (msg.assistant_mode === "demo") {
          const demoBadge = document.createElement("span");
          demoBadge.className = "demo-tag";
          demoBadge.textContent = "DEMO";
          metaLeft.appendChild(demoBadge);
        }
        if (msg.detected_topic) {
          const topic = document.createElement("span");
          topic.className = "topic-tag";
          topic.textContent = msg.detected_topic;
          metaLeft.appendChild(topic);
        }
      }

      const timeEl = document.createElement("span");
      timeEl.textContent = formatTime(msg.timestamp);
      meta.appendChild(metaLeft);
      meta.appendChild(timeEl);
      card.appendChild(meta);

      if (msg.role === "user" && msg.has_image) {
        const localPhotoUrl = state.photoUrlByMsgId.get(msg.id);
        if (localPhotoUrl) {
          const imgWrap = document.createElement("div");
          imgWrap.className = "message-photo-wrap";
          const imgEl = document.createElement("img");
          imgEl.className = "message-photo";
          imgEl.src = localPhotoUrl;
          imgEl.alt = t("photoAttachedTitle");
          imgWrap.appendChild(imgEl);
          card.appendChild(imgWrap);
        } else {
          const photoTag = document.createElement("span");
          photoTag.className = "message-photo-badge";
          photoTag.textContent = t("photoAttachedBadge");
          card.appendChild(photoTag);
        }
      }

      const textEl = document.createElement("p");
      textEl.className = "message-text";
      textEl.textContent = msg.text;
      card.appendChild(textEl);

      if (msg.role === "assistant") {
        if (msg.diagnosis_card) {
          const cardInfo = msg.diagnosis_card;
          const vCard = document.createElement("div");
          vCard.className = "verified-card";

          const vHeader = document.createElement("div");
          vHeader.className = "verified-card-header";
          const idPill = document.createElement("span");
          idPill.className = "case-id-pill";
          idPill.textContent = `${t("caseLabel")}: ${cardInfo.case_id} · ${cardInfo.crop}`;
          const duePill = document.createElement("span");
          duePill.className = "followup-pill";
          duePill.textContent = `${t("followupDueLabel")}: ${cardInfo.followup_due_date}`;
          vHeader.appendChild(idPill);
          vHeader.appendChild(duePill);
          vCard.appendChild(vHeader);

          const vTag = document.createElement("div");
          vTag.className = "verified-tag-row";
          vTag.textContent = `✓ ${cardInfo.verification_tag}`;
          vCard.appendChild(vTag);

          if (Array.isArray(cardInfo.treatment_steps) && cardInfo.treatment_steps.length > 0) {
            const stepsTitle = document.createElement("div");
            stepsTitle.className = "verified-meta-box";
            const strong = document.createElement("strong");
            strong.textContent = t("verifiedStepsLabel");
            stepsTitle.appendChild(strong);
            const ol = document.createElement("ol");
            ol.className = "verified-steps-list";
            cardInfo.treatment_steps.forEach((step) => {
              const li = document.createElement("li");
              li.textContent = step;
              ol.appendChild(li);
            });
            stepsTitle.appendChild(ol);
            vCard.appendChild(stepsTitle);
          }

          if (cardInfo.safe_dosage) {
            const doseBox = document.createElement("div");
            doseBox.className = "verified-meta-box";
            const s = document.createElement("strong");
            s.textContent = `${t("safeDosageLabel")}: `;
            doseBox.appendChild(s);
            doseBox.appendChild(document.createTextNode(cardInfo.safe_dosage));
            vCard.appendChild(doseBox);
          }

          if (cardInfo.safety_precautions) {
            const safeBox = document.createElement("div");
            safeBox.className = "verified-meta-box";
            const s = document.createElement("strong");
            s.textContent = `${t("safetyPrecautionsLabel")}: `;
            safeBox.appendChild(s);
            safeBox.appendChild(document.createTextNode(cardInfo.safety_precautions));
            vCard.appendChild(safeBox);
          }

          card.appendChild(vCard);
        }

        if (msg.router_telemetry) {
          const telemetryEl = document.createElement("div");
          telemetryEl.className = `router-telemetry-badge ${
            msg.router_telemetry.cache_hit ? "is-cache-hit" : "is-smart-routed"
          }`;
          if (msg.router_telemetry.cache_hit) {
            const latencyText =
              typeof msg.router_telemetry.latency_ms === "number"
                ? ` · ${Math.round(msg.router_telemetry.latency_ms)}ms`
                : "";
            telemetryEl.textContent = `⚡ Semantic Cache${latencyText}`;
          } else {
            const modelText = msg.router_telemetry.model_used
              ? ` · ${msg.router_telemetry.model_used}`
              : "";
            telemetryEl.textContent = `🧠 Smart Routed${modelText}`;
          }
          card.appendChild(telemetryEl);
        }

        const actions = document.createElement("div");
        actions.className = "assistant-actions";

        const playBtn = document.createElement("button");
        playBtn.type = "button";
        playBtn.className = "play-audio-btn";
        playBtn.dataset.msgId = msg.id;
        const speakPayloadMsg =
          msg.diagnosis_card && msg.diagnosis_card.tts_summary
            ? { ...msg, text: msg.diagnosis_card.tts_summary }
            : msg;
        playBtn.addEventListener("click", () => {
          primeAudioPlayback();
          replayMessage(speakPayloadMsg);
        });
        actions.appendChild(playBtn);
        card.appendChild(actions);

        if (Array.isArray(msg.references) && msg.references.length > 0) {
          const refBlock = document.createElement("div");
          refBlock.className = "references-block";

          const refHeading = document.createElement("p");
          refHeading.className = "references-heading";
          refHeading.textContent = t("referencesHeading");
          refBlock.appendChild(refHeading);

          const refList = document.createElement("div");
          refList.className = "references-list";

          msg.references.forEach((ref) => {
            const link = document.createElement("a");
            link.className = "ref-link";
            link.href = ref.url;
            link.target = "_blank";
            link.rel = "noopener noreferrer";

            const main = document.createElement("div");
            main.className = "ref-link-main";

            const titleSpan = document.createElement("span");
            titleSpan.className = "ref-title";
            titleSpan.textContent = ref.title;

            const srcSpan = document.createElement("span");
            srcSpan.className = "ref-source";
            srcSpan.textContent = ref.source;

            main.appendChild(titleSpan);
            main.appendChild(srcSpan);

            const kindSpan = document.createElement("span");
            kindSpan.className = "ref-kind";
            kindSpan.textContent = `${ref.kind === "video" ? t("refVideo") : t("refGuide")} ↗`;

            link.appendChild(main);
            link.appendChild(kindSpan);
            refList.appendChild(link);
          });

          refBlock.appendChild(refList);
          card.appendChild(refBlock);
        }
      }

      els.messageList.appendChild(card);
    });

    updatePlayingButtonStates();
    scrollChatToBottom();
  }

  function switchTab(tabName) {
    state.activeTab = tabName;
    const isDiagnose = tabName === "diagnose";
    const isTracker = tabName === "tracker";
    const isMetrics = tabName === "metrics";

    if (els.tabDiagnoseBtn) {
      els.tabDiagnoseBtn.classList.toggle("active", isDiagnose);
      els.tabDiagnoseBtn.setAttribute("aria-selected", String(isDiagnose));
    }
    if (els.tabTrackerBtn) {
      els.tabTrackerBtn.classList.toggle("active", isTracker);
      els.tabTrackerBtn.setAttribute("aria-selected", String(isTracker));
    }
    if (els.tabMetricsBtn) {
      els.tabMetricsBtn.classList.toggle("active", isMetrics);
      els.tabMetricsBtn.setAttribute("aria-selected", String(isMetrics));
    }

    els.chatContainer.classList.toggle("hidden", !isDiagnose);
    if (els.voiceDock) els.voiceDock.classList.toggle("hidden", !isDiagnose);
    if (els.trackerView) els.trackerView.classList.toggle("hidden", !isTracker);
    if (els.metricsView) els.metricsView.classList.toggle("hidden", !isMetrics);

    if (isTracker || isMetrics) {
      refreshCasesAndMetrics();
    }
  }

  function renderTracker() {
    if (!els.trackerCaseList) return;
    const cases = Array.isArray(state.cases) ? state.cases : [];
    const awaitingCount = cases.filter((c) => c.status === "Awaiting Follow-up").length;
    if (els.trackerPendingBadge) {
      els.trackerPendingBadge.textContent = String(awaitingCount);
      els.trackerPendingBadge.classList.toggle("hidden", awaitingCount === 0);
    }

    els.trackerCaseList.innerHTML = "";
    if (els.trackerEmptyState) {
      els.trackerEmptyState.classList.toggle("hidden", cases.length > 0);
    }
    if (cases.length === 0) return;

    cases.forEach((c) => {
      const card = document.createElement("article");
      card.className = "case-card";

      const top = document.createElement("div");
      top.className = "case-card-top";
      const idSpan = document.createElement("span");
      idSpan.className = "case-id-pill";
      idSpan.textContent = `${c.case_id} · ${c.crop}`;

      const statusSpan = document.createElement("span");
      const statusCls =
        c.status === "Worked"
          ? "status-worked"
          : c.status === "Needs Escalation"
          ? "status-escalation"
          : "status-awaiting";
      statusSpan.className = `case-status-badge ${statusCls}`;
      statusSpan.textContent = c.status;
      top.appendChild(idSpan);
      top.appendChild(statusSpan);
      card.appendChild(top);

      const qEl = document.createElement("p");
      qEl.className = "case-query-text";
      qEl.textContent = c.symptom_query;
      card.appendChild(qEl);

      const metaLine = document.createElement("p");
      metaLine.className = "case-meta-line";
      metaLine.textContent = `${t("followupDueLabel")}: ${c.followup_due_date} · ${c.verified_source}`;
      card.appendChild(metaLine);

      const notesInput = document.createElement("input");
      notesInput.type = "text";
      notesInput.className = "case-notes-input";
      notesInput.placeholder = t("notesPlaceholder");
      notesInput.value = c.farmer_notes || "";
      card.appendChild(notesInput);

      const btnRow = document.createElement("div");
      btnRow.className = "outcome-btn-row";
      [
        { key: "worked", label: t("workedBtn"), cls: "btn-worked" },
        { key: "partial", label: t("partialBtn"), cls: "btn-partial" },
        { key: "not_worked", label: t("notWorkedBtn"), cls: "btn-not-worked" },
      ].forEach((opt) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = `outcome-btn ${opt.cls}`;
        b.textContent = opt.label;
        b.addEventListener("click", () => {
          submitCaseOutcome(c.case_id, opt.key, notesInput.value);
        });
        btnRow.appendChild(b);
      });
      card.appendChild(btnRow);

      if (c.second_line_advice) {
        const alertBox = document.createElement("div");
        alertBox.className = "escalation-alert-box";
        const strong = document.createElement("strong");
        strong.textContent = `${t("escalationTitle")} `;
        alertBox.appendChild(strong);
        alertBox.appendChild(document.createTextNode(c.second_line_advice));
        card.appendChild(alertBox);
      }

      els.trackerCaseList.appendChild(card);
    });
  }

  function renderMetrics() {
    const m = state.metrics || {
      total_cases_diagnosed: 0,
      treatments_verified: 0,
      recovery_success_rate: 0,
      escalated_cases: 0,
      worked_cases: 0,
      awaiting_followup_cases: 0,
      outcomes_recorded: 0,
    };
    if (els.metricTotalCases) els.metricTotalCases.textContent = String(m.total_cases_diagnosed);
    if (els.metricVerifiedCases) els.metricVerifiedCases.textContent = String(m.treatments_verified);
    if (els.metricRecoveryRate) els.metricRecoveryRate.textContent = `${m.recovery_success_rate}%`;
    if (els.metricEscalatedCases) els.metricEscalatedCases.textContent = String(m.escalated_cases);

    if (els.metricsHealthBar) {
      const h = state.healthInfo;
      const modeLabel = h ? h.gemini_mode : state.backendMode === "gemini" ? "Live" : "Demo";
      const dbLabel = h ? h.db_status : "connected";
      els.metricsHealthBar.textContent = `System Health: SQLite (${dbLabel}) · AI Engine: ${modeLabel} · Tracked Cases: ${m.total_cases_diagnosed}`;
    }

    if (els.metricsBreakdownCard) {
      els.metricsBreakdownCard.textContent =
        `Follow-up Summary — Worked: ${m.worked_cases || 0} · Awaiting Check-in: ${m.awaiting_followup_cases || 0} · Escalated to Officer: ${m.escalated_cases || 0} (Outcomes logged: ${m.outcomes_recorded || 0})`;
    }
  }

  async function refreshCasesAndMetrics() {
    try {
      const [casesRes, healthRes] = await Promise.all([
        fetch("/api/cases"),
        fetch("/api/health"),
      ]);
      if (casesRes.ok) {
        const payload = await casesRes.json();
        state.cases = Array.isArray(payload.cases) ? payload.cases : [];
        state.metrics = payload.metrics || null;
      }
      if (healthRes.ok) {
        state.healthInfo = await healthRes.json();
        updateModeBadge(state.healthInfo.mode);
      }
      renderTracker();
      renderMetrics();
    } catch {
      // Ignore transient network errors when refreshing tracker/metrics
    }
  }

  async function submitCaseOutcome(caseId, outcome, farmerNotes = "") {
    try {
      const res = await fetch(`/api/cases/${encodeURIComponent(caseId)}/outcome`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          outcome,
          farmer_notes: (farmerNotes || "").trim(),
        }),
      });
      if (!res.ok) throw new Error("Failed to save outcome");
      const data = await res.json();
      if (data.case) {
        const idx = state.cases.findIndex((c) => c.case_id === caseId);
        if (idx >= 0) {
          state.cases[idx] = data.case;
        } else {
          state.cases.unshift(data.case);
        }
      }
      if (data.metrics) state.metrics = data.metrics;
      renderTracker();
      renderMetrics();
    } catch {
      showNotice(t("errNetwork"), true);
    }
  }

  function handleDiagnoseSuccess(data, userText, source = "text", sentPhotoUrl = null) {
    removeThinkingBubble();
    if (!state.sessionId) {
      state.sessionId = `sess_${Date.now().toString(36)}`;
      safeStorageSet(STORAGE_SESSION_KEY, state.sessionId);
    }

    const userMsgId = `u_${Date.now().toString(36)}`;
    const assistantMsgId = `a_${Date.now().toString(36)}`;
    const nowIso = new Date().toISOString();

    if (sentPhotoUrl) {
      state.photoUrlByMsgId.set(userMsgId, sentPhotoUrl);
    }

    const userMsg = {
      id: userMsgId,
      role: "user",
      text: userText || (data.case && data.case.symptom_query) || "",
      language: state.language,
      timestamp: nowIso,
      source,
      has_image: Boolean(sentPhotoUrl),
    };

    const assistantMsg = {
      id: assistantMsgId,
      role: "assistant",
      text: data.diagnosis_summary,
      language: state.language,
      timestamp: nowIso,
      source: "voice",
      detected_topic: data.detected_topic,
      assistant_mode: data.assistant_mode,
      router_telemetry: data.router_telemetry || null,
      references: Array.isArray(data.references) ? data.references : [],
      diagnosis_card: {
        case_id: data.case_id,
        status: data.status,
        followup_due_date: data.followup_due_date,
        crop: data.crop,
        treatment_steps: data.treatment_steps || [],
        safe_dosage: data.safe_dosage,
        safety_precautions: data.safety_precautions,
        verification_tag: data.verification_tag,
        verified_source: data.verified_source,
        tts_summary: data.tts_summary || data.diagnosis_summary,
      },
    };

    state.historyMessages = [...state.historyMessages, userMsg, assistantMsg];
    updateModeBadge(data.assistant_mode);
    renderHistory(state.historyMessages);
    saveActiveConversation(state.sessionId, state.language, state.historyMessages);
    refreshCasesAndMetrics();

    if (data.fallback_reason) {
      showNotice(
        "Gemini AI is temporarily unavailable. Showing offline demo guidance. Please retry.",
        false
      );
    }

    const speakText = data.tts_summary || data.diagnosis_summary;
    const speakTarget = { ...assistantMsg, text: speakText };
    if (state.autoSpeak) {
      replayMessage(speakTarget);
    } else {
      setUIState("idle");
    }
  }

  function handleTurnSuccess(data, sentPhotoUrl = null) {
    removeThinkingBubble();
    state.sessionId = data.session_id;
    safeStorageSet(STORAGE_SESSION_KEY, data.session_id);

    if (sentPhotoUrl && Array.isArray(data.history)) {
      const lastUserMsg = [...data.history].reverse().find((m) => m.role === "user");
      if (lastUserMsg && lastUserMsg.has_image) {
        state.photoUrlByMsgId.set(lastUserMsg.id, sentPhotoUrl);
      }
    }

    updateModeBadge(data.assistant_mode);
    if (data.router_telemetry && Array.isArray(data.history)) {
      const latestAssistant = [...data.history]
        .reverse()
        .find((m) => m.role === "assistant");
      if (latestAssistant && !latestAssistant.router_telemetry) {
        latestAssistant.router_telemetry = data.router_telemetry;
      }
    }
    renderHistory(data.history);
    saveActiveConversation(data.session_id, state.language, data.history);

    if (data.fallback_reason) {
      showNotice(
        "Gemini AI is temporarily unavailable. Showing offline demo guidance. Please retry.",
        false
      );
    }

    const lastAssistant = [...(data.history || [])]
      .reverse()
      .find((m) => m.role === "assistant");

    const audioPayload = {
      reply_text: data.reply_text,
      tts_language: data.tts_language,
      audio_base64: data.audio_base64,
      audio_mime_type: data.audio_mime_type,
    };
    state.lastAssistantPayload = data.audio_base64 ? audioPayload : null;
    if (lastAssistant && data.audio_base64) {
      state.audioCacheByMsgId.set(lastAssistant.id, audioPayload);
    }

    if (state.autoSpeak) {
      if (data.audio_base64 && data.audio_mime_type) {
        playResponseAudio(audioPayload, lastAssistant ? lastAssistant.id : null);
      } else {
        // Automatically fetch and play /api/tts (gTTS native Telugu/English) without OS voice warnings
        replayMessage(lastAssistant || { id: "latest-reply", text: data.reply_text });
      }
    } else {
      setUIState("idle");
    }
  }

  async function sendTextTurn(text, source = "text") {
    const trimmed = text.trim();
    const attachedPhoto = state.pendingPhoto;
    if ((!trimmed && !attachedPhoto) || state.uiState === "processing") return;

    primeAudioPlayback();
    stopCurrentSpeech();
    hideNotice();
    closeHistoryPanel();
    setUIState("processing");
    showThinkingBubble();

    let sentPhotoUrl = null;
    try {
      let response;
      if (attachedPhoto) {
        sentPhotoUrl = attachedPhoto.previewUrl;
        const formData = new FormData();
        formData.append("image", attachedPhoto.blob, "crop-photo.jpg");
        formData.append("query", trimmed);
        formData.append("language", state.language);
        if (state.sessionId) {
          formData.append("session_id", state.sessionId);
        }
        clearPendingPhoto(false);

        response = await fetch("/api/diagnose", {
          method: "POST",
          body: formData,
        });
      } else {
        response = await fetch("/api/diagnose", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: state.sessionId,
            query: trimmed,
            language: state.language,
          }),
        });
      }

      if (!response.ok) {
        const err = await response.json().catch(() => ({}));
        throw new Error(err.detail || t("errNetwork"));
      }
      const data = await response.json();
      handleDiagnoseSuccess(
        data,
        trimmed || (data.case && data.case.symptom_query) || "",
        attachedPhoto ? "photo" : source,
        sentPhotoUrl
      );
    } catch (err) {
      removeThinkingBubble();
      if (sentPhotoUrl) {
        URL.revokeObjectURL(sentPhotoUrl);
      }
      const msg = err.message || t("errNetwork");
      showNotice(msg, true);
      setUIState("error", msg);
    }
  }

  async function sendVoiceBlob(blob) {
    setUIState("processing", t("processingVoiceDetail"));
    els.liveTranscriptBox.classList.add("hidden");
    showThinkingBubble();

    const attachedPhoto = state.pendingPhoto;
    let sentPhotoUrl = null;

    const formData = new FormData();
    const ext = state.recordedMimeType.includes("ogg")
      ? "ogg"
      : state.recordedMimeType.includes("mp4")
      ? "m4a"
      : "webm";
    formData.append("audio", blob, `farmer-voice.${ext}`);
    formData.append("language", state.language);
    if (state.sessionId) {
      formData.append("session_id", state.sessionId);
    }
    if (state.browserTranscript.trim()) {
      formData.append("browser_transcript", state.browserTranscript.trim());
    }
    if (attachedPhoto) {
      sentPhotoUrl = attachedPhoto.previewUrl;
      formData.append("image", attachedPhoto.blob, "crop-photo.jpg");
      clearPendingPhoto(false);
    }
    formData.append("include_tts", "false");

    try {
      const response = await fetch("/api/diagnose", {
        method: "POST",
        body: formData,
      });
      if (!response.ok) {
        const err = await response.json().catch(() => ({}));
        const detail =
          response.status === 422
            ? t("errTranscribeFailed")
            : err.detail || t("errTranscribeFailed");
        throw new Error(detail);
      }
      const data = await response.json();
      handleDiagnoseSuccess(
        data,
        (data.case && data.case.symptom_query) || state.browserTranscript.trim() || "",
        "voice",
        sentPhotoUrl
      );
    } catch (err) {
      removeThinkingBubble();
      if (sentPhotoUrl) {
        URL.revokeObjectURL(sentPhotoUrl);
      }
      const msg = err.message || t("errTranscribeFailed");
      showNotice(msg, true);
      setUIState("error", msg);
    }
  }

  // ---- Audio Recording + Voice Activity Detection (VAD) ----

  function pickSupportedMimeType() {
    if (typeof MediaRecorder === "undefined") return "";
    const candidates = [
      "audio/webm;codecs=opus",
      "audio/webm",
      "audio/ogg;codecs=opus",
      "audio/mp4",
    ];
    return candidates.find((type) => MediaRecorder.isTypeSupported(type)) || "";
  }

  function startAudioMeterAndVAD(stream, recordingToken) {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      state.audioCtx = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);

      const timeData = new Uint8Array(analyser.fftSize);
      const startMs = Date.now();
      let noiseFloor = 0.012;
      let speechAboveSince = 0;
      let lastSpeechMs = 0;

      const tick = () => {
        if (!state.isRecording || state.recordingToken !== recordingToken) return;
        analyser.getByteTimeDomainData(timeData);

        let sumSq = 0;
        for (let i = 0; i < timeData.length; i += 1) {
          const centered = (timeData[i] - 128) / 128;
          sumSq += centered * centered;
        }
        const rms = Math.sqrt(sumSq / timeData.length);
        const now = Date.now();
        const elapsed = now - startMs;

        // Update visual audio meter bars
        const levelNorm = Math.min(1, rms / 0.18);
        els.meterBars.forEach((bar, i) => {
          const factor = 0.65 + (i % 3) * 0.2;
          const height = Math.max(4, Math.min(18, Math.round(levelNorm * 18 * factor)));
          bar.style.height = `${height}px`;
        });

        // Adaptive noise floor calibration
        if (elapsed <= VAD_CALIBRATION_MS) {
          noiseFloor = noiseFloor * 0.7 + rms * 0.3;
        } else {
          const speechThreshold = Math.min(0.08, Math.max(VAD_MIN_SPEECH_RMS, noiseFloor * 2.2));
          if (rms >= speechThreshold || state.browserTranscript.trim().length > 0) {
            if (!speechAboveSince) {
              speechAboveSince = now;
            }
            if (now - speechAboveSince >= VAD_SPEECH_CONFIRM_MS || state.browserTranscript.trim().length > 0) {
              state.speechDetectedInRecording = true;
              lastSpeechMs = now;
            }
          } else {
            speechAboveSince = 0;
            // Slowly adapt ambient noise floor during silence
            noiseFloor = noiseFloor * 0.96 + rms * 0.04;
          }

          if (
            state.speechDetectedInRecording &&
            lastSpeechMs > 0 &&
            now - lastSpeechMs >= VAD_SILENCE_STOP_MS
          ) {
            stopRecording("vad_silence");
            return;
          }

          if (!state.speechDetectedInRecording && elapsed >= VAD_NO_SPEECH_TIMEOUT_MS) {
            stopRecording("no_speech");
            return;
          }

          if (elapsed >= VAD_MAX_RECORDING_MS) {
            stopRecording("max_duration");
            return;
          }
        }

        state.analyserRaf = requestAnimationFrame(tick);
      };
      tick();
    } catch {
      // Optional analyzer fallback; manual stop still works cleanly
    }
  }

  function startBrowserSpeechRecognition() {
    const SpeechRec =
      window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) return;

    try {
      const rec = new SpeechRec();
      rec.lang = state.language === "en-IN" ? "en-IN" : "te-IN";
      rec.interimResults = true;
      rec.continuous = true;

      let finalChunk = "";
      rec.onresult = (event) => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const piece = event.results[i][0].transcript;
          if (event.results[i].isFinal) {
            finalChunk += `${piece} `;
          } else {
            interim += piece;
          }
        }
        const combined = `${finalChunk}${interim}`.trim();
        state.browserTranscript = combined;
        if (combined) {
          state.speechDetectedInRecording = true;
          els.liveTranscriptBox.classList.remove("hidden");
          els.liveTranscriptText.textContent = combined;
        }
      };

      rec.onerror = () => {
        // Handled cleanly on upload if transcription cannot be obtained
      };
      rec.start();
      state.recognition = rec;
    } catch {
      state.recognition = null;
    }
  }

  function cleanupRecordingResources() {
    if (state.timerInterval) {
      clearInterval(state.timerInterval);
      state.timerInterval = null;
    }
    if (state.analyserRaf) {
      cancelAnimationFrame(state.analyserRaf);
      state.analyserRaf = null;
    }
    if (state.audioCtx) {
      state.audioCtx.close().catch(() => {});
      state.audioCtx = null;
    }
    if (state.recognition) {
      try {
        state.recognition.stop();
      } catch {
        // Ignore already stopped
      }
      state.recognition = null;
    }
    if (state.mediaStream) {
      state.mediaStream.getTracks().forEach((track) => track.stop());
      state.mediaStream = null;
    }
  }

  async function startRecording() {
    if (
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia ||
      typeof MediaRecorder === "undefined"
    ) {
      const msg = t("errMicUnavailable");
      showNotice(msg, true);
      openTextDrawer(true);
      setUIState("error", msg);
      return;
    }

    stopCurrentSpeech();
    hideNotice();
    closeHistoryPanel();
    state.browserTranscript = "";
    state.audioChunks = [];
    state.recordingSubmitted = false;
    state.discardEmptyRecording = false;
    state.speechDetectedInRecording = false;
    state.recordingToken += 1;
    const activeToken = state.recordingToken;

    els.liveTranscriptText.textContent = "";
    els.liveTranscriptBox.classList.add("hidden");

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      state.mediaStream = stream;

      const preferredMime = pickSupportedMimeType();
      const recorder = preferredMime
        ? new MediaRecorder(stream, { mimeType: preferredMime })
        : new MediaRecorder(stream);

      state.recordedMimeType = recorder.mimeType || preferredMime || "audio/webm";
      state.mediaRecorder = recorder;
      state.isRecording = true;

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          state.audioChunks.push(event.data);
        }
      };

      recorder.onstop = () => {
        if (state.recordingSubmitted || activeToken !== state.recordingToken) {
          cleanupRecordingResources();
          return;
        }
        state.recordingSubmitted = true;

        const blob = new Blob(state.audioChunks, {
          type: state.recordedMimeType,
        });
        const shouldDiscard = state.discardEmptyRecording;
        const hadSpeech =
          state.speechDetectedInRecording || Boolean(state.browserTranscript.trim());
        cleanupRecordingResources();
        els.liveTranscriptBox.classList.add("hidden");

        if (shouldDiscard) {
          const msg = t("errNoSpeechDetected");
          showNotice(msg, true);
          setUIState("error", msg);
          return;
        }

        if ((blob.size < 400 && !state.browserTranscript.trim()) || (!hadSpeech && blob.size < 1800)) {
          const msg = t("errRecShort");
          showNotice(msg, true);
          setUIState("error", msg);
          return;
        }
        sendVoiceBlob(blob);
      };

      recorder.start(250);
      setUIState("recording");

      state.recordStartMs = Date.now();
      els.recordingTimer.textContent = "0:00";
      state.timerInterval = setInterval(() => {
        const elapsedSec = Math.floor((Date.now() - state.recordStartMs) / 1000);
        const mins = Math.floor(elapsedSec / 60);
        const secs = String(elapsedSec % 60).padStart(2, "0");
        els.recordingTimer.textContent = `${mins}:${secs}`;
      }, 300);

      startAudioMeterAndVAD(stream, activeToken);
      startBrowserSpeechRecognition();
    } catch (err) {
      cleanupRecordingResources();
      state.isRecording = false;
      const isDenied =
        err && (err.name === "NotAllowedError" || err.name === "PermissionDeniedError");
      const msg = isDenied ? t("errMicDenied") : t("errMicDevice");
      showNotice(msg, true);
      openTextDrawer(true);
      setUIState("error", msg);
    }
  }

  function stopRecording(reason = "manual") {
    if (!state.isRecording || !state.mediaRecorder) return;
    state.isRecording = false;
    if (reason === "no_speech") {
      state.discardEmptyRecording = true;
    }
    try {
      if (state.mediaRecorder.state !== "inactive") {
        state.mediaRecorder.stop();
      }
    } catch {
      cleanupRecordingResources();
      const msg = t("errRecFinish");
      showNotice(msg, true);
      setUIState("error", msg);
    }
  }

  function updateModeBadge(mode) {
    state.backendMode = mode === "gemini" ? "gemini" : "demo";
    const isGemini = state.backendMode === "gemini";
    els.modeBadge.textContent = isGemini ? t("modeGemini") : t("modeDemo");
    els.modeBadge.className = `mode-badge ${isGemini ? "mode-gemini" : "mode-demo"}`;
  }

  async function loadInitialState() {
    updateLanguageUI();
    setUIState("idle");

    // 1. Immediately restore active conversation from localStorage if available
    const savedConversations = readStoredConversations();
    if (state.sessionId) {
      const localConv = savedConversations.find((c) => c.id === state.sessionId);
      if (localConv && Array.isArray(localConv.messages) && localConv.messages.length > 0) {
        if (localConv.language && I18N[localConv.language]) {
          state.language = localConv.language;
          safeStorageSet(STORAGE_LANG_KEY, state.language);
          updateLanguageUI();
        }
        renderHistory(localConv.messages);
      }
    }

    // 2. Fetch backend health & mode
    try {
      const healthRes = await fetch("/api/health");
      if (healthRes.ok) {
        const health = await healthRes.json();
        state.healthInfo = health;
        updateModeBadge(health.mode);
      }
    } catch {
      // Keep default badge on transient error
    }

    await refreshCasesAndMetrics();

    // 3. Sync active session with backend (or restore backend session after restart)
    if (state.sessionId) {
      try {
        const histRes = await fetch(`/api/sessions/${encodeURIComponent(state.sessionId)}`);
        if (histRes.ok) {
          const hist = await histRes.json();
          if (hist.messages && hist.messages.length > 0) {
            renderHistory(hist.messages);
            saveActiveConversation(state.sessionId, state.language, hist.messages);
          } else if (state.historyMessages.length > 0) {
            await syncSessionWithBackend(
              state.sessionId,
              state.language,
              state.historyMessages
            );
          }
        }
      } catch {
        // Keep localStorage history when offline
      }
    }
  }

  // ---- Event Listeners ----

  if (els.tabDiagnoseBtn) {
    els.tabDiagnoseBtn.addEventListener("click", () => switchTab("diagnose"));
  }
  if (els.tabTrackerBtn) {
    els.tabTrackerBtn.addEventListener("click", () => switchTab("tracker"));
  }
  if (els.tabMetricsBtn) {
    els.tabMetricsBtn.addEventListener("click", () => switchTab("metrics"));
  }
  if (els.refreshTrackerBtn) {
    els.refreshTrackerBtn.addEventListener("click", refreshCasesAndMetrics);
  }
  if (els.refreshMetricsBtn) {
    els.refreshMetricsBtn.addEventListener("click", refreshCasesAndMetrics);
  }

  els.micButton.addEventListener("click", () => {
    primeAudioPlayback();
    if (state.isRecording) {
      stopRecording("manual");
    } else {
      startRecording();
    }
  });

  els.langPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      state.language = pill.dataset.lang;
      safeStorageSet(STORAGE_LANG_KEY, state.language);
      updateLanguageUI();
    });
  });

  els.muteToggleBtn.addEventListener("click", () => {
    state.autoSpeak = !state.autoSpeak;
    els.muteToggleBtn.classList.toggle("muted", !state.autoSpeak);
    els.muteToggleBtn.setAttribute("aria-pressed", String(state.autoSpeak));
    els.muteToggleBtn.title = state.autoSpeak
      ? t("muteOnTitle")
      : t("muteOffTitle");
    els.speakerOnIcon.classList.toggle("hidden", !state.autoSpeak);
    els.speakerOffIcon.classList.toggle("hidden", state.autoSpeak);
    if (!state.autoSpeak) {
      stopCurrentSpeech();
    }
  });

  els.historyBtn.addEventListener("click", toggleHistoryPanel);
  els.closeHistoryBtn.addEventListener("click", closeHistoryPanel);

  els.stopSpeakingBtn.addEventListener("click", stopCurrentSpeech);
  els.dismissNoticeBtn.addEventListener("click", hideNotice);

  els.retryAudioBtn.addEventListener("click", () => {
    primeAudioPlayback();
    hideNotice();
    if (state.lastFailedAudioMsg) {
      replayMessage(state.lastFailedAudioMsg);
      return;
    }
    const lastAssistant = [...state.historyMessages]
      .reverse()
      .find((m) => m.role === "assistant");
    if (lastAssistant) {
      replayMessage(lastAssistant);
    }
  });

  els.attachPhotoBtn.addEventListener("click", () => {
    els.photoInput.click();
  });

  els.photoInput.addEventListener("change", (event) => {
    const file = event.target.files && event.target.files[0];
    if (file) {
      handlePhotoSelected(file);
    }
  });

  els.removePhotoBtn.addEventListener("click", () => {
    clearPendingPhoto(true);
  });

  els.replayLastBtn.addEventListener("click", () => {
    primeAudioPlayback();
    if (state.uiState === "speaking") {
      stopCurrentSpeech();
      return;
    }
    const lastAssistant = [...state.historyMessages]
      .reverse()
      .find((m) => m.role === "assistant");
    if (lastAssistant) {
      const targetMsg =
        lastAssistant.diagnosis_card && lastAssistant.diagnosis_card.tts_summary
          ? { ...lastAssistant, text: lastAssistant.diagnosis_card.tts_summary }
          : lastAssistant;
      replayMessage(targetMsg);
      return;
    }
    if (state.lastAssistantPayload && state.lastAssistantPayload.audio_base64) {
      playResponseAudio(state.lastAssistantPayload, null);
    }
  });

  els.toggleTextBtn.addEventListener("click", () => {
    openTextDrawer(true);
  });

  els.textForm.addEventListener("submit", (event) => {
    event.preventDefault();
    primeAudioPlayback();
    const value = els.textInput.value;
    if (!value.trim() && !state.pendingPhoto) return;
    els.textInput.value = "";
    sendTextTurn(value, state.pendingPhoto ? "photo" : "text");
  });

  els.newChatBtn.addEventListener("click", () => {
    stopCurrentSpeech();
    removeThinkingBubble();
    hideNotice();
    closeHistoryPanel();
    clearPendingPhoto(true);
    state.photoUrlByMsgId.forEach((url) => URL.revokeObjectURL(url));
    state.photoUrlByMsgId.clear();
    if (state.isRecording) {
      state.discardEmptyRecording = true;
      stopRecording("new_chat");
    }
    // Preserve previous conversation in localStorage; start a brand-new session
    state.sessionId = null;
    state.lastAssistantPayload = null;
    state.lastFailedAudioMsg = null;
    state.audioCacheByMsgId.forEach((cached) => {
      if (cached && cached.ttsAudioUrl && cached.ttsAudioUrl.startsWith("blob:")) {
        URL.revokeObjectURL(cached.ttsAudioUrl);
      }
    });
    state.audioCacheByMsgId.clear();
    safeStorageRemove(STORAGE_SESSION_KEY);
    renderHistory([]);
    renderSavedConversationsList();
    setUIState("idle", t("freshChatNotice"));
  });

  if ("speechSynthesis" in window) {
    window.speechSynthesis.getVoices();
    window.speechSynthesis.onvoiceschanged = () => {
      window.speechSynthesis.getVoices();
    };
  }

  loadInitialState();
})();
