/**
 * Interactive photo gallery carousel shown in Floor Plan mode.
 * Supports keyboard arrows, touch swipe, thumbnail filmstrip, and teleport-to-room.
 */
export class GalleryCarousel {
  constructor({ modalEl, photos, onTeleportRoom }) {
    this.modalEl = modalEl;
    this.photos = photos || [];
    this.onTeleportRoom = onTeleportRoom;
    this.index = 0;
    this.isOpen = false;

    this.imgEl = modalEl.querySelector('#gallery-img');
    this.titleEl = modalEl.querySelector('#gallery-title');
    this.counterEl = modalEl.querySelector('#gallery-counter');
    this.thumbsEl = modalEl.querySelector('#gallery-thumbs');
    this.btnPrev = modalEl.querySelector('#gallery-prev');
    this.btnNext = modalEl.querySelector('#gallery-next');
    this.btnClose = modalEl.querySelector('#gallery-close');
    this.btnTeleport = modalEl.querySelector('#gallery-teleport');
    this.stageEl = modalEl.querySelector('.gallery-stage');

    this.thumbButtons = [];
    this.touchStartX = null;

    this._buildThumbs();
    this._bindEvents();
    if (this.photos.length > 0) {
      this._renderSlide(0);
    }
  }

  _buildThumbs() {
    this.thumbsEl.innerHTML = '';
    this.thumbButtons = this.photos.map((photo, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'gallery-thumb';
      btn.setAttribute('aria-label', `View ${photo.title}`);
      btn.title = photo.title;

      const img = document.createElement('img');
      img.src = photo.thumb;
      img.alt = photo.title;
      img.loading = 'lazy';

      const cap = document.createElement('span');
      cap.className = 'gallery-thumb-label';
      cap.textContent = photo.title;

      btn.append(img, cap);
      btn.addEventListener('click', () => this.goTo(idx));
      this.thumbsEl.appendChild(btn);
      return btn;
    });
  }

  _bindEvents() {
    this.btnPrev.addEventListener('click', () => this.prev());
    this.btnNext.addEventListener('click', () => this.next());
    this.btnClose.addEventListener('click', () => this.close());

    this.btnTeleport.addEventListener('click', () => {
      const photo = this.photos[this.index];
      if (!photo) return;
      this.close();
      this.onTeleportRoom?.(photo.roomLabel);
    });

    this.modalEl.addEventListener('click', (e) => {
      if (e.target === this.modalEl) {
        this.close();
      }
    });

    // Touch swipe on the photo stage
    this.stageEl.addEventListener('pointerdown', (e) => {
      if (e.pointerType !== 'touch') return;
      this.touchStartX = e.clientX;
    });

    this.stageEl.addEventListener('pointerup', (e) => {
      if (e.pointerType !== 'touch' || this.touchStartX === null) return;
      const dx = e.clientX - this.touchStartX;
      this.touchStartX = null;
      if (Math.abs(dx) > 42) {
        if (dx < 0) this.next();
        else this.prev();
      }
    });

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
    this._renderSlide(this.index);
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
    this._renderSlide(idx);
  }

  _renderSlide(idx) {
    const photo = this.photos[idx];
    if (!photo) return;

    this.imgEl.classList.add('is-loading');
    this.imgEl.onload = () => this.imgEl.classList.remove('is-loading');
    this.imgEl.src = photo.src;
    this.imgEl.alt = photo.title;

    this.titleEl.textContent = photo.title;
    this.counterEl.textContent = `${idx + 1} / ${this.photos.length}`;
    this.btnTeleport.textContent = `Teleport to ${photo.roomLabel}`;

    this.thumbButtons.forEach((btn, i) => {
      const active = i === idx;
      btn.classList.toggle('active', active);
      if (active) {
        btn.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' });
      }
    });
  }
}
