import * as THREE from 'three';
import { Reflector } from 'three/addons/objects/Reflector.js';

/**
 * Replaces bathroom mirror glass meshes (*_Mirror_Glass) with proximity-gated
 * real-time planar Three.js Reflector mirrors.
 *
 * Performance optimization:
 * - Mirrors are disabled (0 ms GPU cost) in Bird's-Eye / Floor Plan mode.
 * - In Life-Size mode, a mirror only renders when the camera is on its front side
 *   and within `ACTIVE_DISTANCE` meters — so at most one bathroom mirror renders at once.
 */
const ACTIVE_DISTANCE = 4.2;

export class MirrorManager {
  constructor(scene, modelRoot) {
    this.scene = scene;
    this.modelRoot = modelRoot;
    this.mirrors = [];

    this._buildFromModel();
  }

  _buildFromModel() {
    this.modelRoot.updateWorldMatrix(true, true);

    // Collect room floor centers to automatically determine which way each mirror faces
    const floorCenters = {};
    const tmpBox = new THREE.Box3();
    this.modelRoot.traverse((obj) => {
      if (!obj.isMesh) return;
      if (obj.name === 'Floor_Bath2' || obj.name === 'Floor_MasterBath') {
        tmpBox.setFromObject(obj);
        floorCenters[obj.name] = tmpBox.getCenter(new THREE.Vector3());
      }
    });

    const mirrorMeshes = [];
    this.modelRoot.traverse((obj) => {
      if (obj.isMesh && (obj.name.endsWith('_Mirror_Glass') || obj.material?.name === 'Mat_Mirror')) {
        mirrorMeshes.push(obj);
      }
    });

    // Subtle non-skybox mirror backing material shown when mirror is gated off from afar
    const backingMat = new THREE.MeshStandardMaterial({
      color: 0xc2c9d1,
      metalness: 0.18,
      roughness: 0.22,
      envMapIntensity: 0.12,
    });

    for (const origMesh of mirrorMeshes) {
      const box = new THREE.Box3().setFromObject(origMesh);
      const size = box.getSize(new THREE.Vector3());
      const center = box.getCenter(new THREE.Vector3());

      // Determine mirror plane orientation (X-normal wall vs Z-normal wall)
      const isXNormal = size.x < size.z;
      let width, height, normal, rotY, pos;

      if (isXNormal) {
        width = Math.max(0.1, size.z - 0.008);
        height = Math.max(0.1, size.y - 0.008);

        // Pick facing direction toward the bathroom interior center
        let faceSign = -1;
        if (origMesh.name.includes('MasterBath') && floorCenters.Floor_MasterBath) {
          faceSign = floorCenters.Floor_MasterBath.x > center.x ? 1 : -1;
        } else if (origMesh.name.includes('Bath2') && floorCenters.Floor_Bath2) {
          faceSign = floorCenters.Floor_Bath2.x > center.x ? 1 : -1;
        } else {
          faceSign = origMesh.name.includes('MasterBath') ? 1 : -1;
        }

        normal = new THREE.Vector3(faceSign, 0, 0);
        // PlaneGeometry default normal is +Z:
        // rotateY(+PI/2) -> +X, rotateY(-PI/2) -> -X
        rotY = faceSign > 0 ? Math.PI / 2 : -Math.PI / 2;
        pos = new THREE.Vector3(
          faceSign > 0 ? box.max.x + 0.003 : box.min.x - 0.003,
          center.y,
          center.z
        );
      } else {
        width = Math.max(0.1, size.x - 0.008);
        height = Math.max(0.1, size.y - 0.008);
        normal = new THREE.Vector3(0, 0, 1);
        rotY = 0;
        pos = new THREE.Vector3(center.x, center.y, box.max.z + 0.003);
      }

      // Replace original Mat_Mirror material so it never reflects the outdoor skybox
      origMesh.material = backingMat;

      const geo = new THREE.PlaneGeometry(width, height);
      const reflector = new Reflector(geo, {
        clipBias: 0.004,
        textureWidth: 512,
        textureHeight: 512,
        color: 0xd6dde4,
        multisample: 2,
      });

      reflector.name = `${origMesh.name}_Reflector`;
      reflector.position.copy(pos);
      reflector.rotation.y = rotY;
      reflector.visible = false; // Enabled dynamically only when player is in/near bathroom
      this.scene.add(reflector);

      this.mirrors.push({
        name: origMesh.name,
        reflector,
        center: pos.clone(),
        normal,
      });
    }
  }

  update(camera, mode) {
    if (this.mirrors.length === 0) return;

    if (mode !== 'lifesize') {
      for (const m of this.mirrors) {
        m.reflector.visible = false;
      }
      return;
    }

    const camPos = camera.position;
    for (const m of this.mirrors) {
      const dx = camPos.x - m.center.x;
      const dy = camPos.y - m.center.y;
      const dz = camPos.z - m.center.z;
      const distSq = dx * dx + dy * dy + dz * dz;

      if (distSq > ACTIVE_DISTANCE * ACTIVE_DISTANCE) {
        m.reflector.visible = false;
        continue;
      }

      // Check camera is strictly on the reflective front side of the mirror plane
      const sideDot = dx * m.normal.x + dz * m.normal.z;
      m.reflector.visible = sideDot > 0.04;
    }
  }
}
