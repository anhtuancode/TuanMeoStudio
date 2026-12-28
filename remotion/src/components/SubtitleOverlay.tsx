import React from 'react';
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { KeywordHighlight, SceneDef } from '../types';

interface SubtitleOverlayProps {
  scene: Pick<SceneDef, 'startFrame' | 'words' | 'keywords' | 'overlayEffect'>;
  styleMode: 'phrase' | 'single-word';
}

export const SubtitleOverlay: React.FC<SubtitleOverlayProps> = ({ scene, styleMode }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentSec = frame / fps;

  const words = scene.words || [];
  const keywords: KeywordHighlight[] = scene.keywords || [];

  // Visual overlay effects (red vignette / flash / sepia)
  const localFrame = Math.max(0, frame - scene.startFrame);
  const flashOpacity =
    scene.overlayEffect === 'flash_white'
      ? interpolate(localFrame, [0, 6], [0.85, 0], { extrapolateRight: 'clamp' })
      : 0;

  // Determine active word
  const activeIdx = words.findIndex(
    (w) => currentSec >= w.startSec - 0.04 && currentSec <= w.endSec + 0.15
  );

  // Build 4-word chunks for phrase mode
  const chunkSize = 4;
  let displayWords = words.slice(0, chunkSize);
  if (activeIdx >= 0) {
    const chunkIdx = Math.floor(activeIdx / chunkSize);
    displayWords = words.slice(chunkIdx * chunkSize, chunkIdx * chunkSize + chunkSize);
  } else if (words.length > 0 && currentSec > words[words.length - 1].endSec) {
    const lastChunk = Math.floor((words.length - 1) / chunkSize);
    displayWords = words.slice(lastChunk * chunkSize);
  }

  const activeWord = activeIdx >= 0 ? words[activeIdx] : words[0];

  const popScale = activeWord
    ? spring({
        frame: Math.max(0, Math.round((currentSec - activeWord.startSec) * fps)),
        fps,
        config: { damping: 14, stiffness: 260 },
      })
    : 1;

  const findKeywordColor = (wordText: string): string | null => {
    const clean = wordText.toLowerCase().replace(/[^a-z0-9\u00C0-\u024F\u1E00-\u1EFF]/gi, '');
    const match = keywords.find(
      (k) => k.word.toLowerCase().replace(/[^a-z0-9\u00C0-\u024F\u1E00-\u1EFF]/gi, '') === clean
    );
    return match ? match.color : null;
  };

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      {/* Red horror vignette */}
      {scene.overlayEffect === 'red_vignette' && (
        <AbsoluteFill
          style={{
            background:
              'radial-gradient(circle, rgba(240,50,0,0.08) 30%, rgba(200,15,0,0.55) 100%)',
            mixBlendMode: 'multiply',
          }}
        />
      )}

      {/* Sepia flashback tint */}
      {scene.overlayEffect === 'sepia' && (
        <AbsoluteFill
          style={{
            backgroundColor: 'rgba(112, 92, 64, 0.32)',
            backdropFilter: 'saturate(0.35)',
          }}
        />
      )}

      {/* White flash on scene entry */}
      {flashOpacity > 0 && (
        <AbsoluteFill style={{ backgroundColor: `rgba(255,255,255,${flashOpacity})` }} />
      )}

      {/* Safe-zone positioned Subtitles */}
      {styleMode === 'single-word' && activeWord && (
        <div
          style={{
            position: 'absolute',
            left: '8%',
            right: '8%',
            top: '72%',
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
          }}
        >
          <span
            style={{
              fontFamily: 'Montserrat, Arial Black, sans-serif',
              fontWeight: 900,
              fontSize: 74,
              color: findKeywordColor(activeWord.text) ?? '#FFFFFF',
              transform: `scale(${0.85 + popScale * 0.2})`,
              textAlign: 'center',
              lineHeight: 1.15,
              WebkitTextStroke: '4px #000000',
              textShadow: '0 6px 14px rgba(0,0,0,0.9)',
            }}
          >
            {activeWord.text}
          </span>
        </div>
      )}

      {styleMode === 'phrase' && displayWords.length > 0 && (
        <div
          style={{
            position: 'absolute',
            left: '8%',
            right: '12%',
            top: '60%',
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            gap: '10px 14px',
          }}
        >
          {displayWords.map((w, i) => {
            const kwColor = findKeywordColor(w.text);
            const isCurrent = activeWord && w.startSec === activeWord.startSec && w.text === activeWord.text;
            return (
              <span
                key={`${w.startSec}-${i}`}
                style={{
                  fontFamily: 'Montserrat, Arial Black, sans-serif',
                  fontWeight: 900,
                  fontSize: kwColor ? 68 : 60,
                  color: kwColor ?? '#FFFFFF',
                  textTransform: kwColor ? 'uppercase' : 'none',
                  transform: `scale(${isCurrent ? 1.12 : 1})`,
                  transition: 'transform 80ms ease-out',
                  WebkitTextStroke: '3.5px #000000',
                  textShadow: '0 5px 12px rgba(0,0,0,0.95)',
                  lineHeight: 1.15,
                }}
              >
                {w.text}
              </span>
            );
          })}
        </div>
      )}
    </AbsoluteFill>
  );
};
