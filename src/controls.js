import * as THREE from 'three';
import { CONFIG } from './config.js';

/**
 * Handles Life-Size first-person walking (WASD / Arrow keys + mobile joystick),
 * click-and-drag camera look, optional Pointer Lock FPS mode, and door click detection.
 */
export class WalkController {
  constructor({
    camera,
    domElement,
    collision,
    joystickEl,
    knobEl,
    onDoorClick,
    onPointerLockChange,
  }) {
    this.camera = camera;
    this.domElement = domElement;
    this.collision = collision;
    this.joystickEl = joystickEl;
    this.knobEl = knobEl;
    this.onDoorClick = onDoorClick;
    this.onPointerLockChange = onPointerLockChange;

    this.enabled = true;
    this.yaw = CONFIG.initialPose.yaw;
    this.pitch = CONFIG.initialPose.pitch;
    this.keys = new Set();

    this.isDragging = false;
    this.pointerMoved = false;
    this.dragStart = { x: 0, y: 0 };
    this.lastPointer = { x: 0, y: 0 };
    this.activeLookPointerId = null;

    this.isPointerLocked = false;
    this.isTouchDevice =
      'ontouchstart' in window || navigator.maxTouchPoints > 0;

    // Mobile joystick vector (-1..1)
    this.joyVec = { x: 0, y: 0 };
    this.joyPointerId = null;

    this.camera.rotation.order = 'YXZ';
    this._bindEvents();
    this._setupJoystick();
    this._syncTouchUI();
  }

  setEnabled(enabled) {
    this.enabled = enabled;
    if (!enabled) {
      this.keys.clear();
      this.isDragging = false;
      this.activeLookPointerId = null;
      this.joyVec.x = 0;
      this.joyVec.y = 0;
      this.domElement.classList.remove('is-dragging');
      if (this.isPointerLocked && document.exitPointerLock) {
        document.exitPointerLock();
      }
    }
    this._syncTouchUI();
  }

  setPose(x, z, yaw = this.yaw, pitch = 0) {
    const resolved = this.collision.resolvePosition(x, z, CONFIG.playerRadius);
    this.camera.position.set(resolved.x, CONFIG.eyeHeight, resolved.z);
    this.yaw = yaw;
    this.pitch = THREE.MathUtils.clamp(pitch, -1.38, 1.38);
    this.applyRotation();
  }

  applyRotation() {
    this.camera.rotation.set(this.pitch, this.yaw, 0, 'YXZ');
  }

  togglePointerLock() {
    if (!this.enabled) return;
    if (this.isPointerLocked) {
      document.exitPointerLock?.();
    } else {
      this.domElement.requestPointerLock?.();
    }
  }

  _syncTouchUI() {
    if (!this.joystickEl) return;
    const show = this.enabled && this.isTouchDevice;
    this.joystickEl.classList.toggle('hidden', !show);
  }

  _bindEvents() {
    window.addEventListener('keydown', (e) => {
      if (!this.enabled) return;
      if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space'].includes(e.code)) {
        e.preventDefault();
      }
      this.keys.add(e.code);
    });

    window.addEventListener('keyup', (e) => {
      this.keys.delete(e.code);
    });

    window.addEventListener('blur', () => {
      this.keys.clear();
    });

    document.addEventListener('pointerlockchange', () => {
      this.isPointerLocked = document.pointerLockElement === this.domElement;
      this.onPointerLockChange?.(this.isPointerLocked);
    });

    // Mouse / Touch drag-to-look + clean click-to-open-door separation
    this.domElement.addEventListener('pointerdown', (e) => {
      if (!this.enabled) return;
      if (this.isPointerLocked) {
        if (e.button === 0) {
          this.onDoorClick?.(null); // Center-screen crosshair click
        }
        return;
      }
      if (e.button !== 0 && e.pointerType === 'mouse') return;
      if (this.activeLookPointerId !== null) return;

      this.activeLookPointerId = e.pointerId;
      this.isDragging = true;
      this.pointerMoved = false;
      this.dragStart.x = e.clientX;
      this.dragStart.y = e.clientY;
      this.lastPointer.x = e.clientX;
      this.lastPointer.y = e.clientY;
    });

    window.addEventListener('pointermove', (e) => {
      if (!this.enabled) return;

      if (this.isPointerLocked) {
        this.yaw -= e.movementX * CONFIG.fpsSensitivity;
        this.pitch = THREE.MathUtils.clamp(
          this.pitch - e.movementY * CONFIG.fpsSensitivity,
          -1.38,
          1.38
        );
        this.applyRotation();
        return;
      }

      if (!this.isDragging || e.pointerId !== this.activeLookPointerId) return;

      const dx = e.clientX - this.lastPointer.x;
      const dy = e.clientY - this.lastPointer.y;
      this.lastPointer.x = e.clientX;
      this.lastPointer.y = e.clientY;

      const totalDist = Math.hypot(
        e.clientX - this.dragStart.x,
        e.clientY - this.dragStart.y
      );
      if (totalDist > 5) {
        this.pointerMoved = true;
        this.domElement.classList.add('is-dragging');
      }

      const sens = e.pointerType === 'touch' ? CONFIG.lookSensitivity * 1.45 : CONFIG.lookSensitivity;
      // Natural camera-direction drag: drag right -> look right (CW), drag up -> look up
      this.yaw -= dx * sens;
      this.pitch = THREE.MathUtils.clamp(this.pitch - dy * sens, -1.38, 1.38);
      this.applyRotation();
    });

    const endDrag = (e) => {
      if (!this.isDragging || e.pointerId !== this.activeLookPointerId) return;
      const wasClick = !this.pointerMoved;
      this.isDragging = false;
      this.activeLookPointerId = null;
      this.domElement.classList.remove('is-dragging');

      if (wasClick && this.enabled && !this.isPointerLocked) {
        this.onDoorClick?.({ clientX: e.clientX, clientY: e.clientY });
      }
    };

    window.addEventListener('pointerup', endDrag);
    window.addEventListener('pointercancel', endDrag);
  }

  _setupJoystick() {
    if (!this.joystickEl || !this.knobEl) return;
    const maxR = 36;

    const updateKnob = (clientX, clientY) => {
      const rect = this.joystickEl.getBoundingClientRect();
      const cx = rect.left + rect.width * 0.5;
      const cy = rect.top + rect.height * 0.5;
      let dx = clientX - cx;
      let dy = clientY - cy;
      const len = Math.hypot(dx, dy);
      if (len > maxR) {
        dx = (dx / len) * maxR;
        dy = (dy / len) * maxR;
      }
      this.knobEl.style.transform = `translate(${dx}px, ${dy}px)`;
      this.joyVec.x = dx / maxR;
      this.joyVec.y = -dy / maxR; // Up on joystick = forward (+1)
    };

    this.joystickEl.addEventListener('pointerdown', (e) => {
      e.stopPropagation();
      this.joyPointerId = e.pointerId;
      this.joystickEl.setPointerCapture?.(e.pointerId);
      updateKnob(e.clientX, e.clientY);
    });

    this.joystickEl.addEventListener('pointermove', (e) => {
      if (e.pointerId !== this.joyPointerId) return;
      e.stopPropagation();
      updateKnob(e.clientX, e.clientY);
    });

    const resetJoy = (e) => {
      if (e.pointerId !== this.joyPointerId) return;
      this.joyPointerId = null;
      this.joyVec.x = 0;
      this.joyVec.y = 0;
      this.knobEl.style.transform = 'translate(0px, 0px)';
    };

    this.joystickEl.addEventListener('pointerup', resetJoy);
    this.joystickEl.addEventListener('pointercancel', resetJoy);
  }

  update(dt) {
    if (!this.enabled) return;

    let forwardInput = 0;
    let strafeInput = 0;

    if (this.keys.has('KeyW') || this.keys.has('ArrowUp')) forwardInput += 1;
    if (this.keys.has('KeyS') || this.keys.has('ArrowDown')) forwardInput -= 1;
    if (this.keys.has('KeyD') || this.keys.has('ArrowRight')) strafeInput += 1;
    if (this.keys.has('KeyA') || this.keys.has('ArrowLeft')) strafeInput -= 1;

    forwardInput += this.joyVec.y;
    strafeInput += this.joyVec.x;

    const mag = Math.hypot(forwardInput, strafeInput);
    if (mag < 0.01) return;

    if (mag > 1) {
      forwardInput /= mag;
      strafeInput /= mag;
    }

    const sprinting = this.keys.has('ShiftLeft') || this.keys.has('ShiftRight');
    const speed = (sprinting ? CONFIG.sprintSpeed : CONFIG.walkSpeed) * dt;

    // Horizontal forward & right vectors derived from yaw
    const sinY = Math.sin(this.yaw);
    const cosY = Math.cos(this.yaw);
    const fwdX = -sinY;
    const fwdZ = -cosY;
    const rightX = cosY;
    const rightZ = -sinY;

    const moveX = (fwdX * forwardInput + rightX * strafeInput) * speed;
    const moveZ = (fwdZ * forwardInput + rightZ * strafeInput) * speed;

    const nextX = this.camera.position.x + moveX;
    const nextZ = this.camera.position.z + moveZ;

    const resolved = this.collision.resolvePosition(nextX, nextZ, CONFIG.playerRadius);
    this.camera.position.set(resolved.x, CONFIG.eyeHeight, resolved.z);
  }
}
