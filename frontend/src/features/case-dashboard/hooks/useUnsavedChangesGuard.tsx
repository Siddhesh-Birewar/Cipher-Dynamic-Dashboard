import { useCallback, useEffect, useState } from 'react';
import { ConfirmationDialog } from '@/shared/components/ui';

export interface UseUnsavedChangesGuardResult {
  isDirty: boolean;
  setDirty: (dirty: boolean) => void;
  guardAction: (action: () => void) => void;
  dialog: React.ReactNode;
}

export function useUnsavedChangesGuard(): UseUnsavedChangesGuardResult {
  const [isDirty, setDirty] = useState(false);
  const [pendingAction, setPendingAction] = useState<(() => void) | null>(null);

  useEffect(() => {
    if (!isDirty) return;
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload);
    };
  }, [isDirty]);

  const guardAction = useCallback(
    (action: () => void) => {
      if (!isDirty) {
        action();
        return;
      }
      setPendingAction(() => action);
    },
    [isDirty],
  );

  const dialog = (
    <ConfirmationDialog
      open={pendingAction !== null}
      onOpenChange={(open) => {
        if (!open) setPendingAction(null);
      }}
      title="Discard unsaved case edits?"
      description="You have unsaved field edits on this view. Switching tabs or leaving now will discard those unsubmitted changes."
      confirmLabel="Discard changes"
      cancelLabel="Keep editing"
      destructive
      onConfirm={() => {
        const next = pendingAction;
        setPendingAction(null);
        setDirty(false);
        if (next) next();
      }}
    />
  );

  return { isDirty, setDirty, guardAction, dialog };
}
