# CapeViewer — The Cape #06-08 Interactive 3D Apartment Viewer

Interactive WebGL walkthrough and floor plan viewer for **The Cape (25 Amber Road, #06-08)**, built directly from `CapeViewer_2BR.blend` and `exports/CapeViewer_2BR.glb`.

## Features

- **Life-Size Walkthrough:** `WASD` / Arrow keys to move (`Shift` to sprint), click-and-drag to look around, plus an optional **FPS Look** (Pointer Lock) mode (`F`).
- **Interactive Doors & Collision:** Click any hinged room door, frosted-glass bathroom door, or the 3-panel balcony sliding door to smoothly open and close it. Walls and closed doors block movement—open a door to walk through it.
- **Bird's-Eye Floor Plan & Teleport:** Switch between **Life-Size** and **Floor Plan** (`Tab`), hiding ceilings automatically and displaying room labels derived directly from the Blender model. **Double-click** any walkable floor spot (or room label) to teleport there at eye level.
- **360° Coastal Panoramic Backdrop:** Blended from actual balcony views (`_refs/balcony_view1.png`, `balcony_view2.png`, `balcony_view3.png`).
- **Mobile & iOS AR:** Virtual touch joystick + drag-to-look on mobile devices, plus an **AR** button linking `exports/CapeViewer_2BR.usdz` for iOS Quick Look.

## Updating the 3D Model

Whenever you edit `CapeViewer_2BR.blend` and re-export:
1. Replace `exports/CapeViewer_2BR.glb` (and optionally `exports/CapeViewer_2BR.usdz`).
2. Commit and push to GitHub—Cloudflare Pages automatically deploys the update.

The viewer discovers ceilings (`Ceiling*`), floors/rooms (`Floor_*`), hinged doors (`Door_*_Leaf`), balcony sliding doors (`SlidingDoor_Panel_*`), and wall collisions dynamically from the GLB.

## Local Preview

```bash
python3 -m http.server 8080
```
Then open `http://localhost:8080`.

## Deploying on Cloudflare Pages (`thecape0608.com`)

1. In **Cloudflare Dashboard → Workers & Pages → Create → Pages → Connect to Git**, select `frogmouthfoundry/CapeViewer`.
2. **Build command:** *(leave blank — zero-build static site)*
3. **Build output directory:** `.` (root)
4. Click **Save and Deploy**.
5. Under the Pages project's **Custom domains** tab, add `thecape0608.com` (and optionally `www.thecape0608.com`). Cloudflare automatically configures DNS and SSL.
