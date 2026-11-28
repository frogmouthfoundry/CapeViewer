// Configuration & metadata for The Cape #06-08 3D Apartment Viewer.
// Geometry, doors, ceilings, and room centroids are auto-discovered from the GLB
// so updating exports/CapeViewer_2BR.glb works automatically.

export const CONFIG = {
  modelUrl: './exports/CapeViewer_2BR.glb',
  usdzUrl: './exports/CapeViewer_2BR.usdz',
  skyboxUrl: './assets/panorama/skybox_360.jpg',

  // Panorama azimuth offset (radians) to align balcony_view3/1/2 with apartment compass:
  // South (+Z) looks over Balcony & bay windows -> sea view (view2) slightly right, condos (view1) left,
  // East (+X) Master Bedroom bay window -> Amber condos (view3 & view1).
  skyboxRotationY: 0.22,

  // Life-size walkthrough parameters (meters)
  eyeHeight: 1.62,
  walkSpeed: 2.6,
  sprintSpeed: 4.4,
  playerRadius: 0.25,
  lookSensitivity: 0.0032,
  fpsSensitivity: 0.0022,

  // Default spawn: inside Living Room looking south-southeast toward the Balcony & sea view
  initialPose: {
    position: { x: 1.85, y: 1.62, z: -4.2 },
    yaw: Math.PI + 0.14, // Facing +Z (South) with slight lean toward East
    pitch: -0.02,
  },

  // Door swing defaults (used as fallback if a future GLB exports a door closed at 0 deg)
  doorFallbackSign: {
    Door_Entrance: -1,
    Door_HS: -1,
    Door_Study: 1,
    Door_Bedroom2: -1,
    Door_MasterSuite: 1,
    Door_Bath2: 1,
    Door_Bath2_Shower: 1,
  },

  // Friendly labels for door tooltips
  doorLabels: {
    Door_Entrance: 'Entrance Door',
    Door_HS: 'Household Shelter Door',
    Door_Study: 'Study Door',
    Door_Bedroom2: 'Bedroom 2 Door',
    Door_MasterSuite: 'Master Suite Door',
    Door_Bath2: 'Bath 2 Door',
    Door_Bath2_Shower: 'Bath 2 Shower Glass Door',
    SlidingMasterBath: 'Master Bath Sliding Door',
    SlidingLoftCloset: 'Loft Black Glass Closet Doors',
    SlidingDoor: 'Balcony Sliding Door',
  },

  // Mapping from GLB Floor_* mesh names to clean room display names
  // Floor_Dining_Kitchen is automatically split into "Dining" (west) & "Kitchen" (east)
  roomFloorMap: {
    Floor_Living: { label: 'Living', walkable: true },
    Floor_Dining_Kitchen: { label: 'Dining & Kitchen', walkable: true, splitDiningKitchen: true },
    Floor_Kitchen_HS_Entry: { label: 'Kitchen', walkable: true, hideLabel: true },
    Floor_Hallway: { label: 'Hallway', walkable: true, hideLabel: true },
    Floor_MasterVestibule: { label: 'Master Bedroom', walkable: true, hideLabel: true },
    Floor_HS: { label: 'HS', walkable: true },
    Floor_HS_Threshold: { label: 'HS', walkable: true, hideLabel: true },
    Floor_Bath2: { label: 'Bath 2', walkable: true },
    Floor_MasterBath: { label: 'Master Bath', walkable: true },
    Floor_Study: { label: 'Study', walkable: true },
    Floor_Bedroom2: { label: 'Bedroom 2', walkable: true },
    Floor_MasterBedroom: { label: 'Master Bedroom', walkable: true },
    Floor_WalkInCloset: { label: 'Walk-In Closet', walkable: true },
    Floor_Thresh_Study: { label: 'Study', walkable: true, hideLabel: true },
    Floor_Thresh_Bed2: { label: 'Bedroom 2', walkable: true, hideLabel: true },
    Floor_Balcony: { label: 'Balcony', walkable: true },
    Floor_AC_Ledge: { label: 'AC Ledge', walkable: false },
  },

  // Real apartment photo gallery (displayed as a carousel in Floor Plan mode)
  galleryPhotos: [
    {
      id: 'living_room',
      title: 'Living Room',
      roomLabel: 'Living',
      src: './assets/gallery/living_room.jpg',
      thumb: './assets/gallery/living_room_thumb.jpg',
    },
    {
      id: 'balcony',
      title: 'Balcony',
      roomLabel: 'Balcony',
      src: './assets/gallery/balcony.jpg',
      thumb: './assets/gallery/balcony_thumb.jpg',
    },
    {
      id: 'kitchen',
      title: 'Kitchen & Dining',
      roomLabel: 'Kitchen',
      src: './assets/gallery/kitchen.jpg',
      thumb: './assets/gallery/kitchen_thumb.jpg',
    },
    {
      id: 'study',
      title: 'Study',
      roomLabel: 'Study',
      src: './assets/gallery/study.jpg',
      thumb: './assets/gallery/study_thumb.jpg',
    },
    {
      id: 'bedroom2-ground',
      title: 'Bedroom 2',
      roomLabel: 'Bedroom 2',
      src: './assets/gallery/bedroom2-ground.jpg',
      thumb: './assets/gallery/bedroom2-ground_thumb.jpg',
    },
    {
      id: 'bedroom2-loft',
      title: 'Bedroom 2 — Loft',
      roomLabel: 'Bedroom 2',
      src: './assets/gallery/bedroom2-loft.jpg',
      thumb: './assets/gallery/bedroom2-loft_thumb.jpg',
    },
    {
      id: 'master_room',
      title: 'Master Bedroom',
      roomLabel: 'Master Bedroom',
      src: './assets/gallery/master_room.jpg',
      thumb: './assets/gallery/master_room_thumb.jpg',
    },
    {
      id: 'master_room_bath',
      title: 'Master Bath',
      roomLabel: 'Master Bath',
      src: './assets/gallery/master_room_bath.jpg',
      thumb: './assets/gallery/master_room_bath_thumb.jpg',
    },
  ],
};
