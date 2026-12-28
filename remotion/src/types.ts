export type LightingPreset =
  | 'daylight'
  | 'horror_red'
  | 'somber_dark'
  | 'warm_twist'
  | 'sepia_flashback'
  | 'night_glow';

export type EnvironmentType =
  | 'living_room'
  | 'bedroom'
  | 'hallway_door'
  | 'town_street'
  | 'park'
  | 'cemetery_night'
  | 'news_desk';

export type CameraAngle =
  | 'front_medium'
  | 'low_angle'
  | 'high_angle'
  | 'close_up'
  | 'over_shoulder';

export type CameraMotion =
  | 'push_in'
  | 'whip_zoom'
  | 'shake_subtle'
  | 'shake_impact'
  | 'pan_left'
  | 'static';

export type CharacterPose =
  | 'idle'
  | 'wave'
  | 'shock'
  | 'sit'
  | 'fall'
  | 'hug'
  | 'peek';

export type FacialExpression =
  | 'neutral'
  | 'happy'
  | 'shock'
  | 'creepy'
  | 'sad'
  | 'dead_x';

export type HairStyle = 'short' | 'long' | 'bald_beard' | 'bun' | 'spiky';

export interface CharacterDef {
  id: string;
  name: string;
  scale?: number;
  skinColor: string;
  shirtColor: string;
  pantsColor: string;
  hairColor: string;
  hairStyle: HairStyle;
  accessories?: ('glasses' | 'beard' | 'hat')[];
}

export interface ActorPlacement {
  characterId: string;
  position: [number, number, number];
  rotationY?: number;
  pose: CharacterPose;
  expression: FacialExpression;
  overheadText?: string;
  overheadColor?: string;
  showCheckpointFlag?: boolean;
}

export interface KeywordHighlight {
  word: string;
  color: string;
}

export interface WordTiming {
  text: string;
  startSec: number;
  endSec: number;
}

export interface SceneDef {
  id: string;
  narration: string;
  startSec: number;
  durationSec: number;
  startFrame: number;
  durationFrames: number;
  environment: EnvironmentType;
  lightingPreset: LightingPreset;
  palette: {
    background: string;
    wall: string;
    floor: string;
    accent: string;
  };
  camera: {
    angle: CameraAngle;
    motion: CameraMotion;
  };
  actors: ActorPlacement[];
  keywords?: KeywordHighlight[];
  overlayEffect?: 'none' | 'red_vignette' | 'flash_white' | 'sepia';
  words: WordTiming[];
}

export interface BgmSegment {
  track: string;
  startScene: string;
  endScene: string;
  volume?: number;
}

export interface SfxEvent {
  file: string;
  sceneId: string;
  atOffsetSec?: number;
  volume?: number;
}

export interface TimelineData {
  meta: {
    title: string;
    language: string;
    voice: string;
    fps: number;
    width: number;
    height: number;
    subtitleStyle: 'phrase' | 'single-word';
    totalDurationSec: number;
    totalFrames: number;
  };
  audio: {
    bgmSegments: BgmSegment[];
    sfxEvents: SfxEvent[];
  };
  characters: Record<string, CharacterDef>;
  scenes: SceneDef[];
}
