import { useState } from 'react';
import { AlertTriangle } from 'lucide-react';
import { Button, ConfirmationDialog, Label, Textarea } from '@/shared/components/ui';

export interface EmergencyEscalationDialogProps {
  caseReference: string;
  isSubmitting?: boolean;
  disabled?: boolean;
  onConfirmEscalate: (reason: string) => void;
}

export function EmergencyEscalationDialog({
  caseReference,
  isSubmitting = false,
  disabled = false,
  onConfirmEscalate,
}: EmergencyEscalationDialogProps) {
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [reason, setReason] = useState('');
  const [validationError, setValidationError] = useState<string | null>(null);

  function handleOpenConfirm() {
    setValidationError(null);
    setConfirmOpen(true);
  }

  function handleConfirm() {
    const trimmed = reason.trim();
    if (trimmed.length < 5) {
      setValidationError('Provide an escalation justification of at least 5 characters.');
      return;
    }
    setValidationError(null);
    setConfirmOpen(false);
    setReason('');
    onConfirmEscalate(trimmed);
  }

  return (
    <>
      <Button
        type="button"
        variant="destructive"
        size="sm"
        disabled={disabled || isSubmitting}
        onClick={handleOpenConfirm}
      >
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        {isSubmitting ? 'Escalating…' : 'Escalate Case (M06-07)'}
      </Button>

      <ConfirmationDialog
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        title="Confirm Case Escalation"
        description={`Escalate ${caseReference} to supervisory priority review? This transitions workflow status to ESCALATED and logs an immutable audit event.`}
        confirmLabel="Confirm Escalation"
        destructive
        onConfirm={handleConfirm}
      >
        <div className="space-y-1.5">
          <Label htmlFor={`escalate-reason-${caseReference}`}>
            Escalation Justification (Mandatory)
          </Label>
          <Textarea
            id={`escalate-reason-${caseReference}`}
            rows={3}
            value={reason}
            onChange={(e) => {
              setReason(e.target.value);
              if (validationError) setValidationError(null);
            }}
            placeholder="Document immediate risk, deadline breach, or safeguarding basis..."
          />
          {validationError ? (
            <p role="alert" className="text-xs text-[var(--cipher-critical)]">
              {validationError}
            </p>
          ) : null}
        </div>
      </ConfirmationDialog>
    </>
  );
}
