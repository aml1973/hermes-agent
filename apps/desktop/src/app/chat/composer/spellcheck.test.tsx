// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('@assistant-ui/react', async () => {
  const React = await import('react')

  const Root = React.forwardRef<HTMLFormElement, React.ComponentProps<'form'>>(({ children, ...props }, ref) => (
    <form {...props} ref={ref}>
      {children}
    </form>
  ))

  return {
    ComposerPrimitive: {
      Input: ({ children }: { children: React.ReactNode }) => children,
      Root,
      Unstable_TriggerPopoverRoot: ({ children }: { children: React.ReactNode }) => children
    }
  }
})

vi.mock('@nanostores/react', () => ({
  useStore: (store: { get?: () => unknown }) => store?.get?.()
}))

vi.mock('@/app/hud/composer-drag', () => ({
  useHudComposerDrag: () => ({ grabbing: false, onPointerDown: vi.fn() })
}))
vi.mock('@/components/chat/composer-dock', () => ({
  composerFill: '',
  composerFloatingStrip: '',
  composerSurfaceGlass: ''
}))
vi.mock('@/components/ui/button', () => ({ Button: () => null }))
vi.mock('@/contrib/react/slot', () => ({ Slot: () => null }))
vi.mock('@/i18n', () => ({
  useI18n: () => ({
    t: {
      common: { cancel: 'Cancel', save: 'Save' },
      composer: { editingQueuedInComposer: 'Editing queued prompt', message: 'Message' }
    }
  })
}))
vi.mock('@/themes', () => ({ useTheme: () => ({ availableThemes: [], themeName: 'default' }) }))

vi.mock('./attachments', () => ({ AttachmentList: () => null }))
vi.mock('./context-menu', () => ({ ContextMenu: () => null }))
vi.mock('./contrib', () => ({
  COMPOSER_AREAS: { actions: 'actions', bottom: 'bottom', leading: 'leading', top: 'top', underside: 'underside' },
  runComposerMiddleware: async (draft: unknown) => draft
}))
vi.mock('./controls', () => ({ ComposerControls: () => null }))
vi.mock('./directive-actions', () => ({ ComposerDirectiveActions: () => null }))
vi.mock('./help-hint', () => ({ HelpHint: () => null }))
vi.mock('./micro-actions', () => ({ ActionBadges: () => null }))
vi.mock('./queue-panel', () => ({ QueuePanel: () => null }))
vi.mock('./status-stack', () => ({ ComposerStatusStack: () => null }))
vi.mock('./status-stack/coding-row', () => ({ CodingStatusRow: () => null }))
vi.mock('./trigger-popover', () => ({ ComposerTriggerPopover: () => null }))
vi.mock('./url-dialog', () => ({ UrlDialog: () => null }))
vi.mock('./voice-activity', () => ({ VoiceActivity: () => null, VoicePlaybackActivity: () => null }))

vi.mock('./hooks/use-at-completions', () => ({ useAtCompletions: () => ({}) }))
vi.mock('./hooks/use-slash-completions', () => ({ useSlashCompletions: () => ({}) }))
vi.mock('./hooks/use-emoji-completions', () => ({ useEmojiCompletions: () => ({}) }))
vi.mock('./hooks/use-status-presence', () => ({ useSessionStatusPresence: () => false }))
vi.mock('./hooks/use-micro-actions', () => ({ useComposerMicroActions: () => undefined }))
vi.mock('./hooks/use-composer-popout', () => ({
  useComposerPopout: () => ({
    dockProximity: 0,
    dragging: false,
    handleComposerToggle: vi.fn(),
    onComposerGesturePointerDown: vi.fn(),
    popoutAllowed: false,
    popoutPosition: { bottom: 0, right: 0 },
    poppedOut: false
  })
}))
vi.mock('./scope', () => ({
  useComposerScope: () => ({
    $awaitingInput: { get: () => false },
    $messages: { get: () => [] },
    attachments: { $attachments: { get: () => [] } },
    target: 'main'
  })
}))
vi.mock('./hooks/use-composer-draft', () => ({
  useComposerDraft: () => ({
    activeQueueSessionKeyRef: { current: 'session-1' },
    clearDraft: vi.fn(),
    draftRef: { current: '' },
    editorRef: { current: null },
    focusInput: vi.fn(),
    hasText: false,
    insertInlineRefs: vi.fn(),
    insertText: vi.fn(),
    isHelpHint: false,
    isSteerableText: false,
    loadIntoComposer: vi.fn(),
    requestMainFocus: vi.fn(),
    sessionIdRef: { current: 'session-1' },
    setComposerText: vi.fn(),
    stashAt: vi.fn(),
    syncDraftFromEditor: vi.fn()
  })
}))
vi.mock('./hooks/use-composer-undo', () => ({
  useComposerUndo: () => ({
    recordUndoPoint: vi.fn(),
    redo: vi.fn(),
    resetUndoHistory: vi.fn(),
    undo: vi.fn(),
    withUndoPoint: (fn: () => unknown) => fn()
  })
}))
vi.mock('./hooks/use-composer-url-dialog', () => ({
  useComposerUrlDialog: () => ({
    openUrlDialog: vi.fn(),
    setUrlOpen: vi.fn(),
    setUrlValue: vi.fn(),
    submitUrl: vi.fn(),
    urlInputRef: { current: null },
    urlOpen: false,
    urlValue: ''
  })
}))
vi.mock('./hooks/use-composer-queue', () => ({
  useComposerQueue: () => ({
    beginQueuedEdit: vi.fn(),
    drainNextQueued: vi.fn(),
    editingQueuedPrompt: null,
    exitQueuedEdit: vi.fn(),
    queueCurrentDraft: vi.fn(),
    queueEdit: null,
    queueParked: false,
    queuedPrompts: [],
    sendQueuedNow: vi.fn(),
    stepQueuedEdit: vi.fn()
  })
}))
vi.mock('./hooks/use-composer-metrics', () => ({ useComposerMetrics: () => ({ compactPill: false, stacked: false }) }))
vi.mock('./hooks/use-composer-submit', () => ({
  useComposerSubmit: () => ({ queueDraft: vi.fn(), steerDraft: vi.fn(), submitDraft: vi.fn() })
}))
vi.mock('./hooks/use-composer-placeholder', () => ({ useComposerPlaceholder: () => 'Message' }))
vi.mock('./hooks/use-composer-trigger', () => ({
  useComposerTrigger: () => ({
    argStageEmpty: true,
    ascendTriggerPath: vi.fn(),
    closeTrigger: vi.fn(),
    commitTypedSlashDirective: vi.fn(),
    moveTriggerActive: vi.fn(),
    refreshTrigger: vi.fn(),
    replaceTriggerWithChip: vi.fn(),
    setTriggerActive: vi.fn(),
    slashFreeTextArgStage: false,
    trigger: null,
    triggerActive: 0,
    triggerActiveExplicit: false,
    triggerItems: [],
    triggerKeyConsumedRef: { current: false },
    triggerLoading: false
  })
}))
vi.mock('./hooks/use-composer-drop', () => ({
  useComposerDrop: () => ({
    dragActive: false,
    handleDragEnter: vi.fn(),
    handleDragLeave: vi.fn(),
    handleDragOver: vi.fn(),
    handleDrop: vi.fn(),
    handleInputDragOver: vi.fn(),
    handleInputDrop: vi.fn()
  })
}))
vi.mock('./hooks/use-composer-branch', () => ({
  useComposerBranch: () => ({
    handleBranchOff: vi.fn(),
    handleConvertBranch: vi.fn(),
    handleListBranches: vi.fn(),
    handleSwitchBranch: vi.fn(),
    openInWorktree: vi.fn()
  })
}))
vi.mock('./hooks/use-composer-esc-cancel', () => ({ useComposerEscCancel: () => undefined }))
vi.mock('./hooks/use-composer-voice', () => ({
  useComposerVoice: () => ({
    conversation: {
      level: 0,
      muted: false,
      status: 'idle',
      stopTurn: vi.fn(),
      toggleMute: vi.fn()
    },
    dictate: vi.fn(),
    endConversation: vi.fn(),
    handleToggleAutoSpeak: vi.fn(),
    startConversation: vi.fn(),
    voiceActivityState: { elapsedSeconds: 0, level: 0, status: 'idle' },
    voiceConversationActive: false,
    voiceStatus: 'idle'
  })
}))

const { ChatBar } = await import('./index')

afterEach(cleanup)

describe('ChatBar native spellcheck', () => {
  it('enables spellcheck on the visible editor but not the hidden assistant-ui binding', () => {
    const { container } = render(
      <ChatBar
        busy={false}
        disabled={false}
        onCancel={vi.fn()}
        onSubmit={vi.fn(() => true)}
        state={{
          model: { canSwitch: false, model: 'test-model', provider: 'test-provider' },
          tools: { enabled: false, label: 'Tools' },
          voice: { active: false, enabled: false }
        }}
      />
    )

    expect(screen.getByRole('textbox', { name: 'Message' }).getAttribute('spellcheck')).toBe('true')
    expect(container.querySelector('textarea.sr-only')?.getAttribute('spellcheck')).toBe('false')
  })
})
