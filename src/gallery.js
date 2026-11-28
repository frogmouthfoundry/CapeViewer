/**
 * Frameless 3D Cover Flow / album-rack photo gallery carousel for Floor Plan mode.
 * Displays 5 photos at once with the center photo pushed forward in Z,
 * side cards angled back with subtle desaturation & blur, click-to-focus on side cards,
 * swipe / wheel / keyboard navigation, indicator dots, and a clean "Teleport" action.
 */
export class GalleryCarousel {
  constructor({ modalEl, photos, onTeleportRoom }) {
    this.modalEl = modalEl;
    this.photos = photos || [];
    this.onTeleportRoom = onTeleportRoom;
    this.index = 0;
    this.isOpen = false;

    this.titleEl = modalEl.querySelector('#gallery-title');
    this.counterEl = modalEl.querySelector('#gallery-counter');
    this.trackEl = modalEl.querySelector('#coverflow-track');
    this.dotsEl = modalEl.querySelector('#gallery-dots');
    this.btnPrev = modalEl.querySelector('#gallery-prev');
    this.btnNext = modalEl.querySelector('#gallery-next');
    this.btnClose = modalEl.querySelector('#gallery-close');
    this.btnTeleport = modalEl.querySelector('#gallery-teleport');
    this.stageEl = modalEl.querySelector('.coverflow-stage');

    this.cardEls = [];
    this.dotEls = [];
    this.pointerStartX = null;
    this.lastWheelTime = 0;

    this._buildCards();
    this._buildDots();
    this._bindEvents();

    if (this.photos.length > 0) {
      this._updateLayout();
    }
  }

  _buildCards() {
    this.trackEl.innerHTML = '';
    this.cardEls = this.photos.map((photo, idx) => {
      const card = document.createElement('button');
      card.type = 'button';
      card.className = 'coverflow-card';
      card.setAttribute('aria-label', photo.title);

      const frame = document.createElement('div');
      frame.className = 'coverflow-frame';

      const img = document.createElement('img');
      img.src = photo.src;
      img.alt = photo.title;
      img.draggable = false;
      img.loading = idx <= 2 || idx >= this.photos.length - 2 ? 'eager' : 'lazy';

      const caption = document.createElement('div');
      caption.className = 'coverflow-card-label';
      caption.textContent = photo.title;

      frame.append(img, caption);
      card.appendChild(frame);

      card.addEventListener('click', (e) => {
        e.stopPropagation();
        if (idx !== this.index) {
          this.goTo(idx);
        }
      });

      this.trackEl.appendChild(card);
      return card;
    });
  }

  _buildDots() {
    this.dotsEl.innerHTML = '';
    this.dotEls = this.photos.map((photo, idx) => {
      const dot = document.createElement('button');
      dot.type = 'button';
      dot.className = 'gallery-dot';
      dot.setAttribute('aria-label', `View ${photo.title}`);
      dot.title = photo.title;
      dot.addEventListener('click', (e) => {
        e.stopPropagation();
        this.goTo(idx);
      });
      this.dotsEl.appendChild(dot);
      return dot;
    });
  }

  _bindEvents() {
    this.btnPrev.addEventListener('click', (e) => {
      e.stopPropagation();
      this.prev();
    });
    this.btnNext.addEventListener('click', (e) => {
      e.stopPropagation();
      this.next();
    });
    this.btnClose.addEventListener('click', (e) => {
      e.stopPropagation();
      this.close();
    });

    this.btnTeleport.addEventListener('click', (e) => {
      e.stopPropagation();
      const photo = this.photos[this.index];
      if (!photo) return;
      this.close();
      this.onTeleportRoom?.(photo.roomLabel);
    });

    // Clicking dark blurred backdrop closes carousel
    this.modalEl.addEventListener('click', (e) => {
      if (e.target === this.modalEl || e.target === this.stageEl || e.target === this.trackEl) {
        this.close();
      }
    });

    // Touch / pointer swipe across the rack
    this.stageEl.addEventListener('pointerdown', (e) => {
      if (e.pointerType !== 'touch') return;
      this.pointerStartX = e.clientX;
    });

    this.stageEl.addEventListener('pointerup', (e) => {
      if (e.pointerType !== 'touch' || this.pointerStartX === null) return;
      const dx = e.clientX - this.pointerStartX;
      this.pointerStartX = null;
      if (Math.abs(dx) > 40) {
        if (dx < 0) this.next();
        else this.prev();
      }
    });

    // Trackpad / wheel horizontal or vertical cycling
    this.modalEl.addEventListener(
      'wheel',
      (e) => {
        if (!this.isOpen) return;
        e.preventDefault();
        const now = performance.now();
        if (now - this.lastWheelTime < 220) return;
        const delta = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
        if (Math.abs(delta) > 14) {
          this.lastWheelTime = now;
          if (delta > 0) this.next();
          else this.prev();
        }
      },
      { passive: false }
    );

    window.addEventListener('keydown', (e) => {
      if (!this.isOpen) return;
      if (e.code === 'ArrowRight') {
        e.preventDefault();
        this.next();
      } else if (e.code === 'ArrowLeft') {
        e.preventDefault();
        this.prev();
      } else if (e.code === 'Escape') {
        e.preventDefault();
        this.close();
      }
    });
  }

  open(startIndex = null) {
    if (this.photos.length === 0) return;
    if (startIndex !== null && startIndex >= 0 && startIndex < this.photos.length) {
      this.index = startIndex;
    }
    this.isOpen = true;
    this.modalEl.classList.remove('hidden');
    this._updateLayout();
  }

  close() {
    this.isOpen = false;
    this.modalEl.classList.add('hidden');
  }

  toggle() {
    if (this.isOpen) this.close();
    else this.open();
  }

  prev() {
    if (this.photos.length === 0) return;
    this.goTo((this.index - 1 + this.photos.length) % this.photos.length);
  }

  next() {
    if (this.photos.length === 0) return;
    this.goTo((this.index + 1) % this.photos.length);
  }

  goTo(idx) {
    this.index = idx;
    this._updateLayout();
  }

  _signedOffset(idx) {
    const n = this.photos.length;
    let d = (idx - this.index) % n;
    if (d < 0) d += n;
    if (d > n / 2) d -= n;
    return d;
  }

  _updateLayout() {
    const photo = this.photos[this.index];
    if (!photo) return;

    this.titleEl.textContent = photo.title;
    this.counterEl.textContent = `${this.index + 1} / ${this.photos.length}`;
    this.btnTeleport.textContent = 'Teleport';
    this.btnTeleport.title = `Teleport to ${photo.roomLabel}`;

    this.cardEls.forEach((card, idx) => {
      const d = this._signedOffset(idx);
      let slot = 'hidden';
      if (d === 0) slot = '0';
      else if (d === -1) slot = '-1';
      else if (d === 1) slot = '1';
      else if (d === -2) slot = '-2';
      else if (d === 2) slot = '2';
      else slot = d < 0 ? 'hidden-left' : 'hidden-right';

      card.dataset.slot = slot;
      card.tabIndex = Math.abs(d) <= 2 ? 0 : -1;
      card.setAttribute('aria-current', d === 0 ? 'true' : 'false');
    });

    this.dotEls.forEach((dot, idx) => {
      dot.classList.toggle('active', idx === this.index);
    });
  }
}
