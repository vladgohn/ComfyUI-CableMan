import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";

const CABLEMAN_COLOR = "#0007db";
const TARGETS = new Set([
  "CableManSave",
  "CableManPreview",
  "CableManVideoCombine",
  "CableManWanSampler",
  "CableManWanSamplerTest",
]);
const TEST_LAYOUT = "CableManWanSamplerTest";
const VIDEO_COMBINE = "CableManVideoCombine";
const TITLE_DONE = "💯";
const TITLE_VIDEO_COMBINE = "➿CableMan Video Combine";
const DONE_AUDIO_FILE = "./assets/done.wav";

function applyCablemanStyle(node) {
  node.color = CABLEMAN_COLOR;
  node.bgcolor = CABLEMAN_COLOR;
  node.setDirtyCanvas?.(true, true);
}

function chainCallback(object, property, callback) {
  if (object == undefined) {
    return;
  }
  if (property in object && object[property]) {
    const callbackOrig = object[property];
    object[property] = function () {
      const result = callbackOrig.apply(this, arguments);
      return callback.apply(this, arguments) ?? result;
    };
  } else {
    object[property] = callback;
  }
}

function fitHeight(node) {
  node.setSize([node.size[0], node.computeSize([node.size[0], node.size[1]])[1]]);
  node?.graph?.setDirtyCanvas(true);
}

function allowDragFromWidget(widget) {
  widget.onPointerDown = function () {
    return true;
  };
}

function setTitle(node, title) {
  node.title = title;
  node.setDirtyCanvas?.(true, true);
}

async function playDoneSound(node) {
  const url = new URL(DONE_AUDIO_FILE, import.meta.url).toString();

  try {
    node.__rf_done_audio__?.pause?.();
  } catch {}

  try {
    const audio = new Audio(url);
    audio.volume = 0.3;
    audio.currentTime = 0;
    node.__rf_done_audio__ = audio;
    await audio.play();
    return true;
  } catch {}

  return false;
}

function fitText(ctx, text, maxWidth) {
  const value = String(text ?? "");
  if (ctx.measureText(value).width <= maxWidth) {
    return value;
  }
  let trimmed = value;
  while (trimmed.length > 1 && ctx.measureText(`${trimmed}...`).width > maxWidth) {
    trimmed = trimmed.slice(0, -1);
  }
  return `${trimmed}...`;
}

function drawPreviewPlaceholder(ctx, panel) {
  ctx.save();
  ctx.beginPath();
  ctx.rect(panel.x, panel.y, panel.w, panel.h);
  ctx.fillStyle = "#2a2a2a";
  ctx.fill();
  ctx.strokeStyle = "#808080";
  ctx.lineWidth = 2;
  ctx.stroke();

  const gradient = ctx.createLinearGradient(panel.x, panel.y, panel.x + panel.w, panel.y + panel.h);
  gradient.addColorStop(0, "#4b4b4b");
  gradient.addColorStop(1, "#353535");
  ctx.globalAlpha = 0.35;
  ctx.fillStyle = gradient;
  ctx.fillRect(panel.x + 12, panel.y + 12, panel.w - 24, panel.h - 24);
  ctx.globalAlpha = 1;

  ctx.setLineDash([8, 8]);
  ctx.strokeStyle = "#8f8f8f";
  ctx.strokeRect(panel.x + 22, panel.y + 22, panel.w - 44, panel.h - 44);
  ctx.setLineDash([]);

  ctx.fillStyle = "#d2d2d2";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = "bold 28px Arial";
  ctx.fillText("PREVIEW", panel.x + panel.w / 2, panel.y + panel.h / 2 - 16);
  ctx.font = "20px Arial";
  ctx.fillText(`${Math.round(panel.w)} x ${Math.round(panel.h)}`, panel.x + panel.w / 2, panel.y + panel.h / 2 + 22);
  ctx.restore();
}

function installTestLayout(nodeType) {
  const onNodeCreated = nodeType.prototype.onNodeCreated;
  nodeType.prototype.onNodeCreated = function () {
    const result = onNodeCreated?.apply(this, arguments);
    applyCablemanStyle(this);
    this.size = [980, 700];
    this.__cablemanTestLayout = true;
    for (const widget of this.widgets ?? []) {
      if (!widget.__cablemanSized) {
        widget.__cablemanSized = true;
        const originalComputeSize = widget.computeSize?.bind(widget);
        widget.computeSize = (width) => {
          const size = originalComputeSize ? originalComputeSize(width) : [width, LiteGraph.NODE_WIDGET_HEIGHT];
          return [320, size?.[1] ?? LiteGraph.NODE_WIDGET_HEIGHT];
        };
      }
    }
    this.setDirtyCanvas?.(true, true);
    return result;
  };

  const onDrawForeground = nodeType.prototype.onDrawForeground;
  nodeType.prototype.onDrawForeground = function (ctx) {
    onDrawForeground?.apply(this, arguments);
    if (this.flags?.collapsed || !this.__cablemanTestLayout) {
      return;
    }

    const leftWidth = 340;
    const outerGap = 18;
    const previewGap = 24;
    const previewX = outerGap + leftWidth + previewGap;
    const previewY = 70;
    const previewW = Math.max(220, this.size[0] - previewX - outerGap);
    const previewH = Math.max(240, this.size[1] - previewY - outerGap - 18);
    drawPreviewPlaceholder(ctx, { x: previewX, y: previewY, w: previewW, h: previewH });
  };
}

function addVideoPreview(nodeType, isInput = true) {
  chainCallback(nodeType.prototype, "onNodeCreated", function () {
    const element = document.createElement("div");
    const previewNode = this;
    const previewWidget = this.addDOMWidget("videopreview", "preview", element, {
      serialize: false,
      hideOnZoom: false,
      getValue() {
        return element.value;
      },
      setValue(v) {
        element.value = v;
      },
    });
    allowDragFromWidget(previewWidget);
    previewWidget.computeSize = function (width) {
      if (this.aspectRatio && !this.parentEl.hidden) {
        let height = (previewNode.size[0] - 20) / this.aspectRatio + 10;
        if (!(height > 0)) {
          height = 0;
        }
        this.computedHeight = height + 10;
        return [width, height];
      }
      return [width, -4];
    };
    element.addEventListener("contextmenu", (e) => {
      e.preventDefault();
      return app.canvas._mousedown_callback(e);
    }, true);
    element.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      return app.canvas._mousedown_callback(e);
    }, true);
    element.addEventListener("mousewheel", (e) => {
      e.preventDefault();
      return app.canvas._mousewheel_callback(e);
    }, true);
    element.addEventListener("pointermove", (e) => {
      e.preventDefault();
      return app.canvas._mousemove_callback(e);
    }, true);
    element.addEventListener("pointerup", (e) => {
      e.preventDefault();
      return app.canvas._mouseup_callback(e);
    }, true);
    previewWidget.value = { hidden: false, paused: false, params: {}, muted: true };
    previewWidget.parentEl = document.createElement("div");
    previewWidget.parentEl.className = "vhs_preview";
    previewWidget.parentEl.style.width = "100%";
    element.appendChild(previewWidget.parentEl);
    previewWidget.videoEl = document.createElement("video");
    previewWidget.videoEl.controls = false;
    previewWidget.videoEl.loop = true;
    previewWidget.videoEl.muted = true;
    previewWidget.videoEl.style.width = "100%";
    previewWidget.videoEl.addEventListener("loadedmetadata", () => {
      previewWidget.aspectRatio = previewWidget.videoEl.videoWidth / previewWidget.videoEl.videoHeight;
      fitHeight(this);
    });
    previewWidget.videoEl.addEventListener("error", () => {
      previewWidget.parentEl.hidden = true;
      fitHeight(this);
    });
    previewWidget.videoEl.onmouseenter = () => {
      previewWidget.videoEl.muted = previewWidget.value.muted;
    };
    previewWidget.videoEl.onmouseleave = () => {
      previewWidget.videoEl.muted = true;
    };
    previewWidget.imgEl = document.createElement("img");
    previewWidget.imgEl.style.width = "100%";
    previewWidget.imgEl.hidden = true;
    previewWidget.imgEl.onload = () => {
      previewWidget.aspectRatio = previewWidget.imgEl.naturalWidth / previewWidget.imgEl.naturalHeight;
      fitHeight(this);
    };
    previewWidget.parentEl.appendChild(previewWidget.videoEl);
    previewWidget.parentEl.appendChild(previewWidget.imgEl);
    let timeout = null;
    this.updateParameters = (params, forceUpdate) => {
      if (!previewWidget.value.params) {
        if (typeof previewWidget.value !== "object") {
          previewWidget.value = { hidden: false, paused: false };
        }
        previewWidget.value.params = {};
      }
      if (!Object.entries(params).some(([k, v]) => previewWidget.value.params[k] !== v)) {
        return;
      }
      Object.assign(previewWidget.value.params, params);
      if (timeout) {
        clearTimeout(timeout);
      }
      if (forceUpdate) {
        previewWidget.updateSource();
      } else {
        timeout = setTimeout(() => previewWidget.updateSource(), 100);
      }
    };
    previewWidget.updateSource = function () {
      if (this.value.params == undefined) {
        return;
      }
      const params = {};
      Object.assign(params, this.value.params);
      params.timestamp = Date.now();
      this.parentEl.hidden = this.value.hidden;
      if (
        params.format?.split("/")[0] === "video" ||
        (isInput && params.format?.split("/")[1] === "gif") ||
        params.format === "folder"
      ) {
        this.videoEl.autoplay = !this.value.paused && !this.value.hidden;
        this.videoEl.src = api.apiURL("/view?" + new URLSearchParams(params));
        this.videoEl.hidden = false;
        this.imgEl.hidden = true;
      } else if (params.format?.split("/")[0] === "image") {
        this.imgEl.src = api.apiURL("/view?" + new URLSearchParams(params));
        this.videoEl.hidden = true;
        this.imgEl.hidden = false;
      }
    };
    previewWidget.callback = previewWidget.updateSource;
  });
}

app.registerExtension({
  name: "CableMan.Style",
  async beforeRegisterNodeDef(nodeType, nodeData) {
    if (!TARGETS.has(nodeData.name)) {
      return;
    }

    if (nodeData.name === TEST_LAYOUT) {
      installTestLayout(nodeType);
      return;
    }

    if (nodeData.name === VIDEO_COMBINE) {
      addVideoPreview(nodeType, false);
      chainCallback(nodeType.prototype, "onNodeCreated", function () {
        setTitle(this, TITLE_VIDEO_COMBINE);
      });
      chainCallback(nodeType.prototype, "onExecuted", async function (message) {
        if (message?.gifs) {
          this.updateParameters(message.gifs[0], true);
        }
        const doneEnabled = this.widgets?.find((w) => w?.name === "Done")?.value ?? true;
        if (doneEnabled) {
          setTitle(this, TITLE_DONE);
          await playDoneSound(this);
        }
      });
    }

    const onNodeCreated = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      const result = onNodeCreated?.apply(this, arguments);
      applyCablemanStyle(this);
      return result;
    };
  },
});
