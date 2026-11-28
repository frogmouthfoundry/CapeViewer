import * as THREE from 'three';
import { CONFIG } from './config.js';

/**
 * Dynamically generates the Bird's-Eye / Floor Plan overlay (room labels,
 * ceiling cutaway toggle, and double-click teleport reticle) directly from the GLB.
 */
export class FloorPlanManager {
  constructor(scene, modelRoot, labelsContainer, onTeleportRequest) {
    this.scene = scene;
    this.modelRoot = modelRoot;
    this.labelsContainer = labelsContainer;
    this.onTeleportRequest = onTeleportRequest;

    this.ceilingMeshes = [];
    this.walkableFloorMeshes = [];
    this.roomEntries = [];
    this.apartmentCenter = new THREE.Vector3(6, 0, -4);
    this.apartmentSize = new THREE.Vector3(12, 3.4, 8.6);
    this.visible = false;

    this._extractFromModel();
    this._createTeleportReticle();
    this._buildLabelDOM();
  }

  _extractFromModel() {
    this.modelRoot.updateWorldMatrix(true, true);
    const fullBox = new THREE.Box3().setFromObject(this.modelRoot);
    fullBox.getCenter(this.apartmentCenter);
    fullBox.getSize(this.apartmentSize);
    this.apartmentCenter.y = 0.0;

    // Locate kitchen island X to place Dining and Kitchen labels neatly on each side
    let kitchenSplitX = 2.6;
    this.modelRoot.traverse((obj) => {
      if (obj.isMesh && obj.name === 'KB_Cabinet_Base') {
        const b = new THREE.Box3().setFromObject(obj);
        kitchenSplitX = (b.min.x + b.max.x) * 0.5;
      }
    });

    const isCutawayNode = (obj) => {
      let cur = obj;
      while (cur && cur !== this.modelRoot) {
        const n = cur.name || '';
        if (
          n.startsWith('Ceiling') ||
          n.startsWith('Bulkhead_') ||
          /lamp|pendant|cord|wire/i.test(n)
        ) {
          return true;
        }
        cur = cur.parent;
      }
      return false;
    };

    const box = new THREE.Box3();
    this.modelRoot.traverse((obj) => {
      if (!obj.isMesh) return;
      const name = obj.name || '';

      // Hide ceilings, ceiling lamps + suspension wires, and drop bulkheads
      // (including Kitchen/Living drop bulkhead and bay-window divider bulkheads) in Floor Plan mode
      if (isCutawayNode(obj)) {
        this.ceilingMeshes.push(obj);
        return;
      }

      if (name.startsWith('Floor_')) {
        const info = CONFIG.roomFloorMap[name] || {
          label: name.replace(/^Floor_/, '').replace(/_/g, ' '),
          walkable: true,
        };

        if (info.walkable) {
          this.walkableFloorMeshes.push(obj);
        }

        if (info.hideLabel) return;

        box.setFromObject(obj);
        // Elevate label anchor to mid-room height (1.35m) so labels stay centered
        // inside their walls in both angled 3D cutaway and straight top-down views
        const y = box.max.y + 1.35;

        if (info.splitDiningKitchen) {
          // Dining (West of kitchen island)
          this.roomEntries.push({
            label: 'Dining',
            position: new THREE.Vector3((box.min.x + kitchenSplitX - 0.35) * 0.5, y, (box.min.z + box.max.z) * 0.5),
            walkable: true,
          });
          // Kitchen (East of kitchen island)
          this.roomEntries.push({
            label: 'Kitchen',
            position: new THREE.Vector3((kitchenSplitX + 0.35 + box.max.x) * 0.5, y, (box.min.z + box.max.z) * 0.5),
            walkable: true,
          });
        } else {
          const cx = (box.min.x + box.max.x) * 0.5;
          // Stagger adjacent narrow north rooms slightly in Z so pills never touch
          let cz = (box.min.z + box.max.z) * 0.5;
          if (name === 'Floor_WalkInCloset') cz -= 0.35;
          if (name === 'Floor_AC_Ledge') cz -= 0.32;
          const displayLabel = name === 'Floor_WalkInCloset' ? 'Closet' : info.label;
          this.roomEntries.push({
            label: displayLabel,
            position: new THREE.Vector3(cx, y, cz),
            walkable: info.walkable,
          });
        }
      }
    });
  }

  _createTeleportReticle() {
    this.reticleGroup = new THREE.Group();
    this.reticleGroup.visible = false;

    const ringGeo = new THREE.RingGeometry(0.22, 0.31, 40);
    ringGeo.rotateX(-Math.PI / 2);
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0xe5c68e,
      transparent: true,
      opacity: 0.92,
      side: THREE.DoubleSide,
      depthTest: false,
    });
    this.reticleOuter = new THREE.Mesh(ringGeo, ringMat);
    this.reticleOuter.renderOrder = 20;

    const dotGeo = new THREE.CircleGeometry(0.085, 24);
    dotGeo.rotateX(-Math.PI / 2);
    const dotMat = new THREE.MeshBasicMaterial({
      color: 0xffffff,
      transparent: true,
      opacity: 0.95,
      side: THREE.DoubleSide,
      depthTest: false,
    });
    this.reticleDot = new THREE.Mesh(dotGeo, dotMat);
    this.reticleDot.renderOrder = 21;

    this.reticleGroup.add(this.reticleOuter, this.reticleDot);
    this.scene.add(this.reticleGroup);
  }

  _buildLabelDOM() {
    this.labelsContainer.innerHTML = '';
    for (const entry of this.roomEntries) {
      const el = document.createElement('button');
      el.type = 'button';
      el.className = 'room-label-pill';
      el.textContent = entry.label;
      el.title = entry.walkable
        ? `Double-click to teleport to ${entry.label}`
        : entry.label;

      if (entry.walkable) {
        el.addEventListener('dblclick', (e) => {
          e.stopPropagation();
          this.onTeleportRequest(entry.position.x, entry.position.z);
        });
      } else {
        el.style.cursor = 'default';
      }

      this.labelsContainer.appendChild(el);
      entry.el = el;
    }
  }

  setCeilingsVisible(show) {
    for (const mesh of this.ceilingMeshes) {
      mesh.visible = show;
    }
  }

  getRoomCenter(roomLabel) {
    const entry = this.roomEntries.find(
      (e) => e.label.toLowerCase() === roomLabel.toLowerCase()
    );
    return entry ? { x: entry.position.x, z: entry.position.z } : null;
  }

  setLabelsVisible(show) {
    this.visible = show;
    this.labelsContainer.classList.toggle('hidden', !show);
    if (!show) {
      this.hideReticle();
    }
  }

  showReticleAt(point) {
    this.reticleGroup.position.set(point.x, point.y + 0.03, point.z);
    this.reticleGroup.visible = true;
  }

  hideReticle() {
    this.reticleGroup.visible = false;
  }

  getDefaultBirdsEyePose(topDown = false, aspect = 1.5) {
    const c = this.apartmentCenter;
    const span = Math.max(this.apartmentSize.x, this.apartmentSize.z);
    // Pull back gently on narrow portrait mobile screens so the entire floor plan width stays visible
    const portraitScale = aspect < 1.0 ? Math.min(1.85, 1.05 / Math.max(aspect, 0.45)) : 1.0;
    const dist = span * portraitScale;
    if (topDown) {
      return {
        position: new THREE.Vector3(c.x, dist * 1.18, c.z + 0.15),
        target: new THREE.Vector3(c.x, 0, c.z),
      };
    }
    // Slight architectural cutaway angle with North at top of screen
    return {
      position: new THREE.Vector3(c.x, dist * 1.05, c.z + dist * 0.42),
      target: new THREE.Vector3(c.x, 0, c.z),
    };
  }

  update(camera, width, height, elapsedTime) {
    if (!this.visible) return;

    // Gentle pulse on teleport reticle
    if (this.reticleGroup.visible) {
      const pulse = 1 + Math.sin(elapsedTime * 5.0) * 0.1;
      this.reticleOuter.scale.set(pulse, 1, pulse);
    }

    const projected = new THREE.Vector3();
    for (const entry of this.roomEntries) {
      projected.copy(entry.position).project(camera);
      if (projected.z > 1) {
        entry.el.style.display = 'none';
        continue;
      }
      const sx = (projected.x * 0.5 + 0.5) * width;
      const sy = (-projected.y * 0.5 + 0.5) * height;
      entry.el.style.display = '';
      entry.el.style.left = `${sx}px`;
      entry.el.style.top = `${sy}px`;
    }
  }
}
