// Single source of truth for the three required modules.
export const MODULES = {
  visual_qa: {
    key: "visual_qa",
    path: "/visual-qa",
    number: 1,
    title: "Visual Q&A",
    tagline: "Ask questions about any photo taken on campus.",
    approach: "Vision-language model + campus knowledge base (RAG)",
    accent: "indigo",
    icon: "chat",
  },
  digest: {
    key: "digest",
    path: "/digest",
    number: 2,
    title: "Instant Campus Digest",
    tagline: "Turn whiteboards, notices and posters into clean, structured notes.",
    approach: "OCR + multimodal summarisation",
    accent: "teal",
    icon: "doc",
  },
  dot_connector: {
    key: "dot_connector",
    path: "/dot-connector",
    number: 3,
    title: "Campus Dot-Connector",
    tagline: "Compare related images, spot anomalies and reach one conclusion.",
    approach: "Multi-image reasoning via multi-turn Gemini prompting",
    accent: "violet",
    icon: "layers",
  },
};

export const MODULE_LIST = Object.values(MODULES);

export const STATUS_LABELS = {
  awaiting_ai: "Saved - awaiting AI",
  completed: "Completed",
  failed: "Failed",
};
