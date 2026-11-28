import * as THREE from 'three';
import { CONFIG } from './config.js';

/**
 * Dynamic 2D horizontal collision & room-detection system derived directly from
 * the loaded GLB meshes so future Blender updates remain automatically in sync.
 */
export class CollisionSystem {
  constructor(modelRoot, doorManager) {
    this.modelRoot = modelRoot;
    this.doorManager = doorManager;
    this.staticRects = [];
    this.floorZones = [];
    this.walkableBounds = new THREE.Box2();

    this._buildFromModel();
  }

  _buildFromModel() {
    this.modelRoot.updateWorldMatrix(true, true);

    // Find kitchen island X center to split Dining (west) vs Kitchen (east)
    let kitchenSplitX = 2.6;
    this.modelRoot.traverse((obj) => {
      if (obj.isMesh && obj.name === 'KB_Cabinet_Base') {
        const b = new THREE.Box3().setFromObject(obj);
        kitchenSplitX = (b.min.x + b.max.x) * 0.5;
      }
    });

    const box = new THREE.Box3();
    this.modelRoot.traverse((obj) => {
      if (!obj.isMesh) return;
      const name = obj.name || '';
      box.setFromObject(obj);

      // 1. Collect floor zones for room-name HUD & walkable outer boundary
      if (name.startsWith('Floor_')) {
        const info = CONFIG.roomFloorMap[name] || {
          label: name.replace(/^Floor_/, '').replace(/_/g, ' '),
          walkable: true,
        };
        if (info.walkable) {
          this.walkableBounds.expandByPoint(new THREE.Vector2(box.min.x, box.min.z));
          this.walkableBounds.expandByPoint(new THREE.Vector2(box.max.x, box.max.z));
        }

        if (info.splitDiningKitchen) {
          this.floorZones.push({
            name: 'Dining',
            minX: box.min.x,
            maxX: kitchenSplitX,
            minZ: box.min.z,
            maxZ: box.max.z,
          });
          this.floorZones.push({
            name: 'Kitchen',
            minX: kitchenSplitX,
            maxX: box.max.x,
            minZ: box.min.z,
            maxZ: box.max.z,
          });
        } else {
          this.floorZones.push({
            name: info.label,
            minX: box.min.x,
            maxX: box.max.x,
            minZ: box.min.z,
            maxZ: box.max.z,
          });
        }
        return;
      }

      // 2. Skip non-blocking architectural elements
      if (
        name.startsWith('Slab_') ||
        name.startsWith('Ceiling') ||
        name.startsWith('Bulkhead_') ||
        name.startsWith('Door_') ||
        name.startsWith('SlidingDoor_') ||
        name.startsWith('SlidingMasterBath_') ||
        name.startsWith('SlidingLoftCloset_') ||
        name.startsWith('Tile_')
      ) {
        return;
      }

      // 3. Only collide with geometry occupying human body height (0.22m to 1.88m)
      if (box.max.y < 0.22 || box.min.y > 1.88) {
        return;
      }

      // Slightly shrink very narrow doorway-adjacent frames? No, walls already have clean openings!
      this.staticRects.push({
        name,
        minX: box.min.x,
        maxX: box.max.x,
        minZ: box.min.z,
        maxZ: box.max.z,
      });
    });

    // Add an invisible boundary just outside the North Entrance Door so opening it
    // doesn't let the user walk off the floor slab into empty sky.
    const entranceDoor = this.doorManager.doors.find((d) => d.id === 'Door_Entrance');
    if (entranceDoor) {
      const r = entranceDoor.closedRect;
      this.staticRects.push({
        name: 'Entrance_OuterGuard',
        minX: r.minX - 0.5,
        maxX: r.maxX + 0.5,
        minZ: r.minZ - 0.55,
        maxZ: r.minZ - 0.18,
      });
    }
  }

  /**
   * Resolves a desired (x, z) circle of radius r against all static obstacles + closed doors,
   * sliding smoothly along walls.
   */
  resolvePosition(x, z, radius = CONFIG.playerRadius) {
    let rx = x;
    let rz = z;

    // Keep within outer apartment floor footprint
    if (!this.walkableBounds.isEmpty()) {
      rx = THREE.MathUtils.clamp(rx, this.walkableBounds.min.x + radius, this.walkableBounds.max.x - radius);
      rz = THREE.MathUtils.clamp(rz, this.walkableBounds.min.y + radius, this.walkableBounds.max.y - radius);
    }

    const doorRects = this.doorManager.getBlockingRects();

    // Run 3 relaxation passes to cleanly resolve corners
    for (let pass = 0; pass < 3; pass++) {
      for (let i = 0; i < this.staticRects.length; i++) {
        const res = this._pushOutOfRect(rx, rz, radius, this.staticRects[i]);
        rx = res.x;
        rz = res.z;
      }
      for (let i = 0; i < doorRects.length; i++) {
        const res = this._pushOutOfRect(rx, rz, radius, doorRects[i]);
        rx = res.x;
        rz = res.z;
      }
    }

    return { x: rx, z: rz };
  }

  _pushOutOfRect(cx, cz, r, rect) {
    const closestX = THREE.MathUtils.clamp(cx, rect.minX, rect.maxX);
    const closestZ = THREE.MathUtils.clamp(cz, rect.minZ, rect.maxZ);
    const dx = cx - closestX;
    const dz = cz - closestZ;
    const distSq = dx * dx + dz * dz;

    if (distSq >= r * r) {
      return { x: cx, z: cz };
    }

    // Center is strictly inside the rect: push out via nearest edge
    if (distSq < 1e-8) {
      const left = Math.abs(cx - rect.minX);
      const right = Math.abs(rect.maxX - cx);
      const top = Math.abs(cz - rect.minZ);
      const bottom = Math.abs(rect.maxZ - cz);
      const m = Math.min(left, right, top, bottom);
      if (m === left) return { x: rect.minX - r, z: cz };
      if (m === right) return { x: rect.maxX + r, z: cz };
      if (m === top) return { x: cx, z: rect.minZ - r };
      return { x: cx, z: rect.maxZ + r };
    }

    const dist = Math.sqrt(distSq);
    const push = r - dist;
    return {
      x: cx + (dx / dist) * push,
      z: cz + (dz / dist) * push,
    };
  }

  getRoomNameAt(x, z) {
    for (const zone of this.floorZones) {
      if (x >= zone.minX - 0.1 && x <= zone.maxX + 0.1 && z >= zone.minZ - 0.1 && z <= zone.maxZ + 0.1) {
        return zone.name;
      }
    }
    return 'Residence';
  }
}
