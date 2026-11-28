import * as THREE from 'three';
import { CONFIG } from './config.js';

const OPEN_ANGLE_RAD = THREE.MathUtils.degToRad(84);
const DOOR_ANIM_SPEED = 7.5;

export class DoorManager {
  constructor(modelRoot) {
    this.modelRoot = modelRoot;
    this.doors = []; // Unified list of interactive doors (hinged + sliding)
    this.interactableMeshes = [];
    this.meshToDoor = new Map();
    this.hoveredDoor = null;

    this._discoverHingedDoors();
    this._discoverSlidingDoors();
    this._discoverSingleSlidingDoor('SlidingMasterBath', 'Master Bath Sliding Door', 0.82);
    this._discoverSlidingClosetZ('SlidingLoftCloset', 'Loft Black Glass Closet Doors');
  }

  _discoverHingedDoors() {
    const leaves = [];
    this.modelRoot.traverse((obj) => {
      if (/^Door_(.+)_Leaf$/.test(obj.name)) {
        leaves.push(obj);
      }
    });

    for (const leaf of leaves) {
      const baseName = leaf.name.replace(/_Leaf$/, '');
      const initialRotY = leaf.rotation.y || 0;
      const swingSign =
        Math.abs(initialRotY) > 0.05
          ? Math.sign(initialRotY)
          : CONFIG.doorFallbackSign[baseName] || 1;

      // Measure closed collision box at rotation.y = 0
      const savedY = leaf.rotation.y;
      leaf.rotation.y = 0;
      leaf.updateWorldMatrix(true, true);
      const closedBox = new THREE.Box3().setFromObject(leaf);
      // Ensure minimum collision thickness (glass doors are 1.4cm thick)
      const dx = closedBox.max.x - closedBox.min.x;
      const dz = closedBox.max.z - closedBox.min.z;
      const pad = 0.035;
      const closedRect = {
        minX: closedBox.min.x - (dx < dz ? pad : 0),
        maxX: closedBox.max.x + (dx < dz ? pad : 0),
        minZ: closedBox.min.z - (dz < dx ? pad : 0),
        maxZ: closedBox.max.z + (dz < dx ? pad : 0),
      };

      // Start closed for clean architectural presentation & interactive collision
      leaf.rotation.y = 0;
      leaf.updateWorldMatrix(true, true);

      const meshes = [];
      leaf.traverse((child) => {
        if (child.isMesh) {
          meshes.push(child);
        }
      });

      const door = {
        id: baseName,
        type: 'hinged',
        label: CONFIG.doorLabels[baseName] || baseName.replace(/^Door_/, '').replace(/_/g, ' ') + ' Door',
        node: leaf,
        meshes,
        swingSign,
        closedAngle: 0,
        openAngle: swingSign * OPEN_ANGLE_RAD,
        currentAngle: 0,
        targetAngle: 0,
        isOpen: false,
        closedRect,
        savedInitialAngle: savedY,
      };

      this._registerDoor(door);
    }
  }

  _discoverSlidingDoors() {
    const panelGroups = {
      1: [],
      2: [],
      3: [],
    };
    let trackNode = null;

    this.modelRoot.traverse((obj) => {
      if (!obj.isMesh) return;
      if (obj.name === 'SlidingDoor_Track_B' || obj.name === 'SlidingDoor_Track_T') {
        trackNode = obj;
      }
      const m = obj.name.match(/^SlidingDoor_Panel_([123])/);
      if (m) {
        panelGroups[Number(m[1])].push(obj);
      }
    });

    if (panelGroups[2].length === 0 && panelGroups[3].length === 0) return;

    const getGroupBox = (meshes) => {
      const box = new THREE.Box3();
      for (const m of meshes) {
        m.updateWorldMatrix(true, false);
        box.expandByObject(m);
      }
      return box;
    };

    const box1 = getGroupBox(panelGroups[1]);
    const box2 = getGroupBox(panelGroups[2]);
    const box3 = getGroupBox(panelGroups[3]);
    const trackBox = trackNode ? new THREE.Box3().setFromObject(trackNode) : box1.clone().union(box3);

    // Record original positions of panel 2 and panel 3 meshes
    const p2Orig = panelGroups[2].map((m) => m.position.x);
    const p3Orig = panelGroups[3].map((m) => m.position.x);

    // Closed offset: flush Panel 3 against right jamb of track; Panel 2 stays centered
    const closedOffset2 = 0;
    const closedOffset3 = Math.max(0, trackBox.max.x - box3.max.x);

    // Open offset: telescope Panel 3 & Panel 2 neatly behind fixed Panel 1 on the left
    const openOffset2 = box1.min.x - box2.min.x + 0.04;
    const openOffset3 = box1.min.x - box3.min.x + 0.08;

    const zCenter = (trackBox.min.z + trackBox.max.z) * 0.5;
    const closedRect = {
      minX: trackBox.min.x,
      maxX: trackBox.max.x,
      minZ: zCenter - 0.08,
      maxZ: zCenter + 0.08,
    };
    const openRect = {
      minX: box1.min.x,
      maxX: box1.max.x + 0.1,
      minZ: zCenter - 0.08,
      maxZ: zCenter + 0.08,
    };

    // Start closed
    panelGroups[2].forEach((m, i) => {
      m.position.x = p2Orig[i] + closedOffset2;
    });
    panelGroups[3].forEach((m, i) => {
      m.position.x = p3Orig[i] + closedOffset3;
    });

    const allMeshes = [...panelGroups[1], ...panelGroups[2], ...panelGroups[3]];
    const door = {
      id: 'SlidingDoor',
      type: 'sliding',
      label: CONFIG.doorLabels.SlidingDoor || 'Balcony Sliding Door',
      meshes: allMeshes,
      panel2: panelGroups[2],
      panel3: panelGroups[3],
      p2Orig,
      p3Orig,
      closedOffset2,
      closedOffset3,
      openOffset2,
      openOffset3,
      progress: 0, // 0 = closed, 1 = open
      targetProgress: 0,
      isOpen: false,
      closedRect,
      openRect,
    };

    this._registerDoor(door);
  }

  _discoverSingleSlidingDoor(prefix, defaultLabel, slideDistanceX = 0.82) {
    const panelMeshes = [];
    let trackNode = null;

    this.modelRoot.traverse((obj) => {
      if (!obj.isMesh) return;
      if (obj.name === `${prefix}_Track_T`) {
        trackNode = obj;
      } else if (obj.name.startsWith(`${prefix}_Panel_`)) {
        panelMeshes.push(obj);
      }
    });

    if (panelMeshes.length === 0) return;

    const panelBox = new THREE.Box3();
    for (const m of panelMeshes) {
      m.updateWorldMatrix(true, false);
      panelBox.expandByObject(m);
    }
    const trackBox = trackNode
      ? new THREE.Box3().setFromObject(trackNode)
      : panelBox.clone();

    // Closed position aligns panel flush with the West (min.x) end of the overhead track;
    // Open position slides East (+X) along the track behind the right frosted glass panel.
    const origX = panelMeshes.map((m) => m.position.x);
    const closedOffset = trackBox.min.x - panelBox.min.x;
    const openOffset = closedOffset + slideDistanceX;

    const zCenter = (panelBox.min.z + panelBox.max.z) * 0.5;
    const panelW = panelBox.max.x - panelBox.min.x;
    const closedRect = {
      minX: trackBox.min.x,
      maxX: trackBox.min.x + panelW,
      minZ: zCenter - 0.08,
      maxZ: zCenter + 0.08,
    };

    // Start closed
    panelMeshes.forEach((m, i) => {
      m.position.x = origX[i] + closedOffset;
    });

    const door = {
      id: prefix,
      type: 'single_sliding',
      label: CONFIG.doorLabels[prefix] || defaultLabel,
      meshes: panelMeshes,
      origX,
      closedOffset,
      openOffset,
      progress: 0,
      targetProgress: 0,
      isOpen: false,
      closedRect,
      openRect: null,
    };

    this._registerDoor(door);
  }

  _discoverSlidingClosetZ(prefix, defaultLabel) {
    const panel1 = [];
    const panel2 = [];
    let trackNode = null;

    this.modelRoot.traverse((obj) => {
      if (!obj.isMesh) return;
      if (obj.name === `${prefix}_Track_T` || obj.name === `${prefix}_Track_B`) {
        trackNode = obj;
      } else if (obj.name.startsWith(`${prefix}_Panel1_`)) {
        panel1.push(obj);
      } else if (obj.name.startsWith(`${prefix}_Panel2_`)) {
        panel2.push(obj);
      }
    });

    if (panel1.length === 0 || panel2.length === 0) return;

    const getBox = (meshes) => {
      const b = new THREE.Box3();
      for (const m of meshes) {
        m.updateWorldMatrix(true, false);
        b.expandByObject(m);
      }
      return b;
    };

    const box1 = getBox(panel1); // South (max.z)
    const box2 = getBox(panel2); // North (min.z)
    const trackBox = trackNode ? new THREE.Box3().setFromObject(trackNode) : box1.clone().union(box2);

    const origZ = panel2.map((m) => m.position.z);
    // Closed: align Panel 2's North edge flush with track North jamb (min.z + 0.028)
    const closedOffset = (trackBox.min.z + 0.028) - box2.min.z;
    // Open: slide Panel 2 South (+Z) to stack cleanly in front of South Panel 1
    const openOffset = box1.max.z - box2.max.z;

    const xCenter = (trackBox.min.x + trackBox.max.x) * 0.5;
    const closedRect = {
      minX: xCenter - 0.06,
      maxX: xCenter + 0.06,
      minZ: trackBox.min.z,
      maxZ: trackBox.max.z,
    };
    const openRect = {
      minX: xCenter - 0.06,
      maxX: xCenter + 0.06,
      minZ: box1.min.z,
      maxZ: box1.max.z,
    };

    // Start closed
    panel2.forEach((m, i) => {
      m.position.z = origZ[i] + closedOffset;
    });

    const door = {
      id: prefix,
      type: 'sliding_z',
      label: CONFIG.doorLabels[prefix] || defaultLabel,
      meshes: [...panel1, ...panel2],
      slidingPanel: panel2,
      origZ,
      closedOffset,
      openOffset,
      progress: 0,
      targetProgress: 0,
      isOpen: false,
      closedRect,
      openRect,
    };

    this._registerDoor(door);
  }

  _registerDoor(door) {
    this.doors.push(door);
    for (const mesh of door.meshes) {
      // Clone material once per door mesh so hover highlight doesn't tint unrelated meshes sharing the same material
      if (mesh.material) {
        mesh.material = mesh.material.clone();
      }
      this.interactableMeshes.push(mesh);
      this.meshToDoor.set(mesh, door);
    }
  }

  getDoorFromMesh(mesh) {
    let cur = mesh;
    while (cur) {
      if (this.meshToDoor.has(cur)) return this.meshToDoor.get(cur);
      cur = cur.parent;
    }
    return null;
  }

  toggleDoor(door) {
    if (!door) return;
    door.isOpen = !door.isOpen;
    if (door.type === 'hinged') {
      door.targetAngle = door.isOpen ? door.openAngle : door.closedAngle;
    } else {
      door.targetProgress = door.isOpen ? 1 : 0;
    }
  }

  setAllOpen(open) {
    for (const door of this.doors) {
      door.isOpen = open;
      if (door.type === 'hinged') {
        door.targetAngle = open ? door.openAngle : door.closedAngle;
      } else {
        door.targetProgress = open ? 1 : 0;
      }
    }
  }

  areAnyClosed() {
    return this.doors.some((d) => !d.isOpen);
  }

  setHoveredDoor(door) {
    if (this.hoveredDoor === door) return;
    if (this.hoveredDoor) {
      this._applyHoverTint(this.hoveredDoor, false);
    }
    this.hoveredDoor = door;
    if (this.hoveredDoor) {
      this._applyHoverTint(this.hoveredDoor, true);
    }
  }

  _applyHoverTint(door, hovered) {
    for (const mesh of door.meshes) {
      const mat = mesh.material;
      if (!mat || !('emissive' in mat)) continue;
      if (hovered) {
        mat.emissive.setHex(0x8a7040);
        mat.emissiveIntensity = 0.28;
      } else {
        mat.emissive.setHex(0x000000);
        mat.emissiveIntensity = 0.0;
      }
    }
  }

  /**
   * Returns 2D horizontal collision rectangles for doors that are currently blocking passage.
   */
  getBlockingRects() {
    const rects = [];
    for (const door of this.doors) {
      if (door.type === 'hinged') {
        // Door blocks movement until swung past ~42 deg
        if (Math.abs(door.currentAngle) < THREE.MathUtils.degToRad(42)) {
          rects.push(door.closedRect);
        }
      } else if (door.type === 'single_sliding') {
        if (door.progress < 0.55) {
          rects.push(door.closedRect);
        }
      } else if (door.type === 'sliding_z') {
        rects.push(door.progress < 0.55 ? door.closedRect : door.openRect);
      } else {
        // 3-panel balcony sliding door: blocks full span until >55% open, then only blocks stacked left panel
        rects.push(door.progress < 0.55 ? door.closedRect : door.openRect);
      }
    }
    return rects;
  }

  update(dt) {
    const alpha = 1 - Math.exp(-DOOR_ANIM_SPEED * dt);
    for (const door of this.doors) {
      if (door.type === 'hinged') {
        const diff = door.targetAngle - door.currentAngle;
        if (Math.abs(diff) > 0.0005) {
          door.currentAngle += diff * alpha;
          if (Math.abs(door.targetAngle - door.currentAngle) < 0.001) {
            door.currentAngle = door.targetAngle;
          }
          door.node.rotation.y = door.currentAngle;
        }
      } else if (door.type === 'single_sliding') {
        const diff = door.targetProgress - door.progress;
        if (Math.abs(diff) > 0.0005) {
          door.progress += diff * alpha;
          if (Math.abs(door.targetProgress - door.progress) < 0.001) {
            door.progress = door.targetProgress;
          }
          const off = THREE.MathUtils.lerp(door.closedOffset, door.openOffset, door.progress);
          door.meshes.forEach((m, i) => {
            m.position.x = door.origX[i] + off;
          });
        }
      } else if (door.type === 'sliding_z') {
        const diff = door.targetProgress - door.progress;
        if (Math.abs(diff) > 0.0005) {
          door.progress += diff * alpha;
          if (Math.abs(door.targetProgress - door.progress) < 0.001) {
            door.progress = door.targetProgress;
          }
          const off = THREE.MathUtils.lerp(door.closedOffset, door.openOffset, door.progress);
          door.slidingPanel.forEach((m, i) => {
            m.position.z = door.origZ[i] + off;
          });
        }
      } else {
        const diff = door.targetProgress - door.progress;
        if (Math.abs(diff) > 0.0005) {
          door.progress += diff * alpha;
          if (Math.abs(door.targetProgress - door.progress) < 0.001) {
            door.progress = door.targetProgress;
          }
          const off2 = THREE.MathUtils.lerp(door.closedOffset2, door.openOffset2, door.progress);
          const off3 = THREE.MathUtils.lerp(door.closedOffset3, door.openOffset3, door.progress);
          door.panel2.forEach((m, i) => {
            m.position.x = door.p2Orig[i] + off2;
          });
          door.panel3.forEach((m, i) => {
            m.position.x = door.p3Orig[i] + off3;
          });
        }
      }
    }
  }
}
