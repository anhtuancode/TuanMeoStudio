import React from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {SubtitleOverlay} from './components/SubtitleOverlay';
import {WordTiming, KeywordHighlight} from './types';

export type MediaTimeline = {
  fps: number;
  total_frames: number;
  scenes: {id: string; start_frame: number; end_frame: number; word_timestamps: WordTiming[];
    highlight_words: string[] | Record<string,string>}[];
};

export const MediaSubtitleComposition: React.FC<{timeline: MediaTimeline}> = ({timeline}) => {
  const frame = useCurrentFrame();
  const scene = timeline.scenes.find(s => frame >= s.start_frame && frame < s.end_frame);
  if (!scene) return null;
  const highlights = scene.highlight_words || [];
  const keywords: KeywordHighlight[] = Array.isArray(highlights)
    ? highlights.map(word => ({word, color:'#FFD020'}))
    : Object.entries(highlights).map(([word,color]) => ({word,color}));
  return <AbsoluteFill><SubtitleOverlay scene={{startFrame:scene.start_frame, words:scene.word_timestamps, keywords}}
    styleMode="phrase" /></AbsoluteFill>;
};
