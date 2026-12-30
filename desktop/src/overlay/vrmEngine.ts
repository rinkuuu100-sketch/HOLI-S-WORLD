import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { VRM, VRMLoaderPlugin, VRMUtils } from "@pixiv/three-vrm";

export interface HoliVRMState {
  speakingNow: boolean;
  vocalLevel: number;
  speechIntensity: number;
  emotionMood: string;
  mouthOpen: number;
  mouthWidth: number;
  mouthRound: number;
  lipPress: number;
  teethShow: number;
  jawDrop: number;
  cheekShift: number;
  smile: number;
  blush: number;
  squint: number;
  browL: number;
  browR: number;
  browTiltL: number;
  browTiltR: number;
  blinkL: number;
  blinkR: number;
  gazeX: number;
  gazeY: number;
  headX: number;
  headY: number;
  headTilt: number;
  nodImpulse: number;
  breath: number;
  simTime: number;
  statusRgb: [number, number, number];
  statusEnergy: number;
}

interface MorphRef {
  mesh: THREE.SkinnedMesh;
  index: number;
}

const ARKIT_KEYS = [
  "jawOpen",
  "jawForward",
  "mouthClose",
  "mouthFunnel",
  "mouthPucker",
  "mouthSmileLeft",
  "mouthSmileRight",
  "mouthFrownLeft",
  "mouthFrownRight",
  "mouthStretchLeft",
  "mouthStretchRight",
  "mouthUpperUpLeft",
  "mouthUpperUpRight",
  "mouthLowerDownLeft",
  "mouthLowerDownRight",
  "mouthRollLower",
  "mouthRollUpper",
  "mouthShrugUpper",
  "cheekPuff",
  "cheekSquintLeft",
  "cheekSquintRight",
  "browInnerUp",
  "browOuterUpLeft",
  "browOuterUpRight",
  "browDownLeft",
  "browDownRight",
  "eyeBlinkLeft",
  "eyeBlinkRight",
  "eyeSquintLeft",
  "eyeSquintRight",
  "eyeWideLeft",
  "eyeWideRight",
  "tongueOut",
] as const;

type ArkitKey = (typeof ARKIT_KEYS)[number];

class HoliVRMEngine {
  private canvas: HTMLCanvasElement | null = null;
  private renderer: THREE.WebGLRenderer | null = null;
  private scene: THREE.Scene;
  private camera: THREE.PerspectiveCamera;
  private rimLight: THREE.DirectionalLight;
  private keyLight: THREE.DirectionalLight;
  private hemiLight: THREE.HemisphereLight;
  private lookTarget = new THREE.Object3D();

  private vrm: VRM | null = null;
  private modelName = "";
  private arkitMap: Partial<Record<ArkitKey, MorphRef[]>> = {};
  private hasArkit = false;
  private sizeMode: "sm" | "md" | "lg" | "full" = "md";

  private headWorldY = 1.48;
  private modelHeight = 1.62;
  private headBaseQuat = new THREE.Quaternion();
  private neckBaseQuat = new THREE.Quaternion();
  private spineBaseQuat = new THREE.Quaternion();
  private chestBaseQuat = new THREE.Quaternion();
  private jawBaseQuat = new THREE.Quaternion();
  private tmpEuler = new THREE.Euler(0, 0, 0, "YXZ");
  private tmpQuat = new THREE.Quaternion();
  private rimCol = new THREE.Color(0xf8fafc);
  private targetRimCol = new THREE.Color(0xf8fafc);
  private lastTs = 0;
  private rafId = 0;
  private ro: ResizeObserver | null = null;

  private latestState: HoliVRMState | null = null;
  private stateProvider: (() => HoliVRMState) | null = null;
  private onStatusCb: ((info: { loaded: boolean; name: string; arkitCount: number; error?: string }) => void) | null = null;

  constructor() {
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(26, 1, 0.05, 30);
    this.camera.position.set(0, 1.48, 1.15);

    this.hemiLight = new THREE.HemisphereLight(0xf6f9ff, 0x3b3348, 1.25);
    this.scene.add(this.hemiLight);

    this.keyLight = new THREE.DirectionalLight(0xfff7f0, 1.55);
    this.keyLight.position.set(1.2, 2.1, 2.2);
    this.scene.add(this.keyLight);

    this.rimLight = new THREE.DirectionalLight(0xf8fafc, 1.35);
    this.rimLight.position.set(-1.3, 1.8, -1.6);
    this.scene.add(this.rimLight);

    this.scene.add(this.lookTarget);
  }

  public init(
    canvas: HTMLCanvasElement,
    stateProvider: () => HoliVRMState,
    onStatus?: (info: { loaded: boolean; name: string; arkitCount: number; error?: string }) => void
  ): void {
    this.canvas = canvas;
    this.stateProvider = stateProvider;
    this.onStatusCb = onStatus ?? null;

    this.renderer = new THREE.WebGLRenderer({
      canvas,
      alpha: true,
      premultipliedAlpha: true,
      antialias: true,
      powerPreference: "high-performance",
      preserveDrawingBuffer: false,
    });
    this.renderer.setClearColor(0x000000, 0);
    this.renderer.clear(true, true, false);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.04;

    this.resize();
    if (this.ro) this.ro.disconnect();
    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(canvas);
  }

  public resize(): void {
    if (!this.canvas || !this.renderer) return;
    const rect = this.canvas.getBoundingClientRect();
    const w = Math.max(64, Math.round(rect.width || this.canvas.clientWidth || 220));
    const h = Math.max(64, Math.round(rect.height || this.canvas.clientHeight || 220));
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.updateCameraFraming();
    this.camera.updateProjectionMatrix();
  }

  public setSizeMode(mode: "sm" | "md" | "lg" | "full"): void {
    this.sizeMode = mode;
    this.updateCameraFraming();
  }

  private updateCameraFraming(): void {
    const aspect = Math.max(0.65, this.camera.aspect || 1);
    const scale = Math.max(0.6, this.modelHeight / 1.62);
    // Bust/portrait framing in compact overlay, slightly wider upper-body view in Full Desktop
    const dist = (this.sizeMode === "full" ? 1.52 : this.sizeMode === "lg" ? 1.04 : 0.96) * scale * Math.max(1, 1.0 / aspect);
    const yOff = this.sizeMode === "full" ? -0.14 * scale : -0.05 * scale;
    this.camera.position.set(0, this.headWorldY + yOff * 0.4, dist);
    this.camera.lookAt(0, this.headWorldY + yOff, 0);
  }

  public setState(state: HoliVRMState): void {
    this.latestState = state;
  }

  public isLoaded(): boolean {
    return this.vrm !== null;
  }

  public getInfo(): { loaded: boolean; name: string; arkitCount: number } {
    return {
      loaded: this.vrm !== null,
      name: this.modelName,
      arkitCount: Object.keys(this.arkitMap).length,
    };
  }

  public disposeModel(): void {
    if (this.rafId) {
      cancelAnimationFrame(this.rafId);
      this.rafId = 0;
    }
    if (this.vrm) {
      this.scene.remove(this.vrm.scene);
      try {
        VRMUtils.deepDispose(this.vrm.scene);
      } catch {
        // Safe fallback on custom meshes
      }
      this.vrm = null;
    }
    this.arkitMap = {};
    this.hasArkit = false;
    this.modelName = "";
    if (this.renderer) {
      this.renderer.clear();
    }
  }

  public async loadArrayBuffer(buffer: ArrayBuffer, label = "Custom Avatar.vrm"): Promise<boolean> {
    const loader = new GLTFLoader();
    loader.register((parser) => new VRMLoaderPlugin(parser));

    try {
      const gltf = await new Promise<any>((resolve, reject) => {
        loader.parse(buffer, "", resolve, reject);
      });
      const vrm = gltf?.userData?.vrm as VRM | undefined;
      if (!vrm) {
        throw new Error("Selected file is not a valid VRM 0.x/1.0 avatar model.");
      }
      this.attachVRM(vrm, label);
      return true;
    } catch (err: any) {
      const msg = err?.message || String(err);
      this.onStatusCb?.({ loaded: false, name: label, arkitCount: 0, error: msg });
      return false;
    }
  }

  public async loadUrl(url: string, label = "Custom Avatar.vrm"): Promise<boolean> {
    try {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`Failed to fetch VRM (${res.status})`);
      const buf = await res.arrayBuffer();
      return await this.loadArrayBuffer(buf, label);
    } catch (err: any) {
      const msg = err?.message || String(err);
      this.onStatusCb?.({ loaded: false, name: label, arkitCount: 0, error: msg });
      return false;
    }
  }

  private attachVRM(vrm: VRM, label: string): void {
    this.disposeModel();

    try {
      VRMUtils.removeUnnecessaryVertices(vrm.scene);
      VRMUtils.combineSkeletons(vrm.scene);
    } catch {
      // Some custom exported VRMs skip optimization safely
    }

    // Rotate VRM 0.x models cleanly so they face forward (+Z toward camera)
    VRMUtils.rotateVRM0(vrm);

    vrm.scene.traverse((obj: any) => {
      obj.frustumCulled = false;
    });

    this.scene.add(vrm.scene);
    this.vrm = vrm;
    this.modelName = label;

    // Lower arms gently from T-pose so the avatar looks relaxed and natural in bust/full view
    this.relaxPose(vrm);

    // Cache base bone orientations for clean additive animation
    this.captureBaseBone("head", this.headBaseQuat);
    this.captureBaseBone("neck", this.neckBaseQuat);
    this.captureBaseBone("spine", this.spineBaseQuat);
    this.captureBaseBone("chest", this.chestBaseQuat);
    this.captureBaseBone("jaw", this.jawBaseQuat);

    // Measure exact model height & head height for automatic portrait framing
    vrm.scene.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(vrm.scene);
    this.modelHeight = Math.max(0.6, box.max.y - box.min.y || 1.62);
    const headNode = vrm.humanoid?.getNormalizedBoneNode("head");
    if (headNode) {
      const hp = new THREE.Vector3();
      headNode.getWorldPosition(hp);
      this.headWorldY = hp.y;
    } else {
      this.headWorldY = box.min.y + this.modelHeight * 0.88;
    }

    // Scan all SkinnedMeshes for ARKit 52 blendshape targets (case-insensitive)
    this.scanArkitBlendshapes(vrm);

    // Hook lookAt target
    if (vrm.lookAt) {
      vrm.lookAt.target = this.lookTarget;
    }

    this.resize();
    this.lastTs = performance.now();
    this.startLoop();

    const arkitCount = Object.keys(this.arkitMap).length;
    this.onStatusCb?.({ loaded: true, name: label, arkitCount });
  }

  private captureBaseBone(boneName: any, out: THREE.Quaternion): void {
    const node = this.vrm?.humanoid?.getNormalizedBoneNode(boneName);
    if (node) out.copy(node.quaternion);
    else out.identity();
  }

  private relaxPose(vrm: VRM): void {
    const lArm = vrm.humanoid?.getNormalizedBoneNode("leftUpperArm");
    const rArm = vrm.humanoid?.getNormalizedBoneNode("rightUpperArm");
    const lFore = vrm.humanoid?.getNormalizedBoneNode("leftLowerArm");
    const rFore = vrm.humanoid?.getNormalizedBoneNode("rightLowerArm");
    if (lArm) lArm.rotation.z = -1.24;
    if (rArm) rArm.rotation.z = 1.24;
    if (lFore) lFore.rotation.z = -0.10;
    if (rFore) rFore.rotation.z = 0.10;
  }

  private scanArkitBlendshapes(vrm: VRM): void {
    const lookup = new Map<string, ArkitKey>();
    for (const k of ARKIT_KEYS) lookup.set(k.toLowerCase(), k);

    this.arkitMap = {};
    vrm.scene.traverse((obj: any) => {
      if (!obj?.isSkinnedMesh || !obj.morphTargetDictionary || !obj.morphTargetInfluences) return;
      for (const [rawName, idx] of Object.entries(obj.morphTargetDictionary)) {
        const clean = rawName.toLowerCase().replace(/^.*[:._]/, "");
        const matched = lookup.get(rawName.toLowerCase()) || lookup.get(clean);
        if (matched && typeof idx === "number") {
          if (!this.arkitMap[matched]) this.arkitMap[matched] = [];
          this.arkitMap[matched]!.push({ mesh: obj as THREE.SkinnedMesh, index: idx });
        }
      }
    });
    this.hasArkit = Object.keys(this.arkitMap).length > 0;
  }

  private setArkit(key: ArkitKey, value: number): void {
    const refs = this.arkitMap[key];
    if (!refs) return;
    const v = Math.max(0, Math.min(1, value));
    for (const r of refs) {
      if (r.mesh.morphTargetInfluences) {
        r.mesh.morphTargetInfluences[r.index] = v;
      }
    }
  }

  private setExpr(name: string, value: number): void {
    const mgr = this.vrm?.expressionManager;
    if (!mgr) return;
    try {
      mgr.setValue(name, Math.max(0, Math.min(1, value)));
    } catch {
      // Expression not present on this model
    }
  }

  private applyAdditiveBone(boneName: any, baseQuat: THREE.Quaternion, pitchX: number, yawY: number, rollZ: number): void {
    const node = this.vrm?.humanoid?.getNormalizedBoneNode(boneName);
    if (!node) return;
    this.tmpEuler.set(pitchX, yawY, rollZ, "YXZ");
    this.tmpQuat.setFromEuler(this.tmpEuler);
    node.quaternion.copy(baseQuat).multiply(this.tmpQuat);
  }

  private startLoop(): void {
    if (this.rafId) cancelAnimationFrame(this.rafId);
    const tick = (now: number) => {
      this.rafId = requestAnimationFrame(tick);
      if (!this.vrm || !this.renderer) return;
      const dt = Math.min(0.05, Math.max(0.001, (now - this.lastTs) / 1000));
      this.lastTs = now;

      const s = this.stateProvider ? this.stateProvider() : this.latestState;
      if (s) this.applyFrame(s, dt);

      this.vrm.update(dt);
      this.renderer.render(this.scene, this.camera);
    };
    this.rafId = requestAnimationFrame(tick);
  }

  private applyFrame(s: HoliVRMState, dt: number): void {
    const v = Math.max(0, Math.min(1, s.vocalLevel));
    const loud = Math.max(0, Math.min(1, (v - 0.56) / 0.44));
    const open = Math.max(0, Math.min(1, s.mouthOpen));
    const round = Math.max(0, Math.min(1, s.mouthRound));
    const width = Math.max(-1, Math.min(1, s.mouthWidth));
    const press = Math.max(0, Math.min(1, s.lipPress));
    const jaw = Math.max(0, Math.min(1, s.jawDrop));
    const shoutBoost = s.speakingNow ? 0.58 + v * 0.80 : 1.0;

    // 1. Dynamic 8-color rim light smoothly tracking Holi's live state
    this.targetRimCol.setRGB(s.statusRgb[0], s.statusRgb[1], s.statusRgb[2]);
    this.rimCol.lerp(this.targetRimCol, 1 - Math.exp(-dt * 5.0));
    this.rimLight.color.copy(this.rimCol);
    this.rimLight.intensity = 1.15 + s.statusEnergy * 1.15 + (s.speakingNow ? v * 0.55 : 0);

    // 2. Standard VRM vowel visemes (works on ALL VRM 0.x / 1.0 models!)
    const closedGuard = 1 - press * 0.92;
    const aa = Math.min(1, open * (1 - round * 0.65) * Math.max(0, 1 - Math.max(0, width) * 0.35) * shoutBoost * closedGuard);
    const ih = Math.min(1, Math.max(0, width) * (0.45 + open * 0.55) * (1 - round) * closedGuard);
    const ee = Math.min(1, Math.max(0, width) * 0.72 * (1 - open * 0.45) * (1 - round) * closedGuard);
    const ou = Math.min(1, round * (1 - open * 0.42) * closedGuard);
    const oh = Math.min(1, round * (0.35 + open * 0.78) * shoutBoost * closedGuard);

    this.setExpr("aa", aa);
    this.setExpr("ih", ih);
    this.setExpr("ee", ee);
    this.setExpr("ou", ou);
    this.setExpr("oh", oh);

    // 3. Emotions & blinks (standard VRM presets)
    const smilePos = Math.max(0, Math.min(1, s.smile));
    const frownPos = Math.max(0, Math.min(1, -s.smile));
    this.setExpr("happy", s.emotionMood === "happy" ? Math.max(0.45, smilePos) : smilePos * 0.78);
    this.setExpr("surprised", s.emotionMood === "surprised" ? Math.max(0.48, loud * 0.8) : loud * 0.25);
    this.setExpr("angry", s.emotionMood === "shout" ? Math.min(0.65, 0.25 + loud * 0.42) : 0);
    this.setExpr("sad", s.emotionMood === "whisper" ? 0.16 : frownPos * 0.45);
    this.setExpr("relaxed", s.emotionMood === "whisper" ? 0.35 : smilePos * 0.22);
    this.setExpr("blinkLeft", s.blinkL);
    this.setExpr("blinkRight", s.blinkR);

    // 4. Full ARKit 52 blendshape driving (when present on the .vrm mesh!)
    if (this.hasArkit) {
      const arkitJaw = Math.min(1, jaw * (0.62 + v * 0.72) * closedGuard);
      this.setArkit("jawOpen", arkitJaw);
      this.setArkit("jawForward", loud * 0.18 * (1 - press));
      this.setArkit("mouthClose", press * (0.65 + (1 - v) * 0.32));
      this.setArkit("mouthFunnel", round * (0.45 + open * 0.55) * closedGuard);
      this.setArkit("mouthPucker", round * (1 - open * 0.48) * 0.9);
      this.setArkit("mouthSmileLeft", smilePos * (1 - round * 0.65));
      this.setArkit("mouthSmileRight", smilePos * (1 - round * 0.65) * 0.96);
      this.setArkit("mouthFrownLeft", frownPos * 0.72);
      this.setArkit("mouthFrownRight", frownPos * 0.72);
      this.setArkit("mouthStretchLeft", Math.max(0, width) * 0.58 * (1 - round));
      this.setArkit("mouthStretchRight", Math.max(0, width) * 0.58 * (1 - round));
      this.setArkit("mouthUpperUpLeft", loud * 0.35 * (1 - round));
      this.setArkit("mouthUpperUpRight", loud * 0.35 * (1 - round));
      this.setArkit("mouthLowerDownLeft", loud * 0.45 * open);
      this.setArkit("mouthLowerDownRight", loud * 0.45 * open);
      this.setArkit("cheekPuff", round * 0.25 * (s.speakingNow ? 0.8 : 0.2));
      this.setArkit("cheekSquintLeft", Math.min(1, s.cheekShift * 0.82 + smilePos * 0.28));
      this.setArkit("cheekSquintRight", Math.min(1, s.cheekShift * 0.78 + smilePos * 0.26));
      this.setArkit("eyeBlinkLeft", s.blinkL);
      this.setArkit("eyeBlinkRight", s.blinkR);
      this.setArkit("eyeSquintLeft", s.squint * 0.72);
      this.setArkit("eyeSquintRight", s.squint * 0.72);
      const wide = s.emotionMood === "surprised" ? 0.55 : loud * 0.28;
      this.setArkit("eyeWideLeft", wide * (1 - s.blinkL));
      this.setArkit("eyeWideRight", wide * (1 - s.blinkR));
      const browUp = Math.max(0, s.browL * 55 + loud * 0.35);
      const browDown = Math.max(0, -s.browTiltL * 3.5);
      this.setArkit("browInnerUp", Math.min(1, browUp * 0.88));
      this.setArkit("browOuterUpLeft", Math.min(1, browUp * 0.74));
      this.setArkit("browOuterUpRight", Math.min(1, Math.max(0, s.browR * 55 + loud * 0.35) * 0.74));
      this.setArkit("browDownLeft", Math.min(1, browDown));
      this.setArkit("browDownRight", Math.min(1, browDown));
      this.setArkit("tongueOut", loud > 0.45 && open > 0.55 ? (loud - 0.45) * 0.26 : 0);
    }

    // 5. Physical jaw bone articulation (adds nuanced weight even beyond blendshapes!)
    const jawPitch = Math.min(0.42, jaw * (0.14 + v * 0.26) * closedGuard);
    this.applyAdditiveBone("jaw", this.jawBaseQuat, jawPitch, 0, 0);

    // 6. Head, neck, spine & breathing momentum (feeds SpringBone hair/cloth physics!)
    const breathRad = s.breath * 0.022;
    const nodRad = s.speakingNow ? s.nodImpulse * (0.08 + loud * 0.12) : 0;
    this.applyAdditiveBone("spine", this.spineBaseQuat, breathRad * 0.7, s.gazeX * 0.05, s.headTilt * 0.18);
    this.applyAdditiveBone("chest", this.chestBaseQuat, breathRad * 0.55, s.gazeX * 0.04, s.headTilt * 0.12);
    this.applyAdditiveBone(
      "neck",
      this.neckBaseQuat,
      -s.gazeY * 0.10 + nodRad * 0.45,
      s.gazeX * 0.16,
      s.headTilt * 0.35
    );
    this.applyAdditiveBone(
      "head",
      this.headBaseQuat,
      -s.gazeY * 0.14 + s.headY * 3.8 + nodRad * 0.75 + (s.speakingNow ? Math.sin(s.simTime * 3.0) * 0.022 : 0),
      s.gazeX * 0.24 + s.headX * 3.2,
      s.headTilt * 0.85
    );

    // 7. Pointer eye gaze target
    this.lookTarget.position.set(s.gazeX * 0.9, this.headWorldY + s.gazeY * 0.45, 2.0);
  }
}

declare global {
  interface Window {
    HoliVRMEngine?: HoliVRMEngine;
  }
}

const singleton = new HoliVRMEngine();
window.HoliVRMEngine = singleton;
export default singleton;
