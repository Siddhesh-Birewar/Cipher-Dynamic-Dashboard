import { type ComponentPropsWithoutRef, type ReactNode } from 'react';
import { ChevronDown, X } from 'lucide-react';
import {
  Accordion as RadixAccordion,
  AlertDialog as RadixAlertDialog,
  Dialog as RadixDialog,
  DropdownMenu as RadixDropdownMenu,
  Tabs as RadixTabs,
  Tooltip as RadixTooltip,
} from 'radix-ui';
import { Button } from '@/shared/components/ui/button';
import { cn } from '@/shared/utils/cn';

/* === Tooltip === */
export const TooltipProvider = RadixTooltip.Provider;
export const Tooltip = RadixTooltip.Root;
export const TooltipTrigger = RadixTooltip.Trigger;

export function TooltipContent({
  className,
  sideOffset = 6,
  ...props
}: ComponentPropsWithoutRef<typeof RadixTooltip.Content>) {
  return (
    <RadixTooltip.Portal>
      <RadixTooltip.Content
        sideOffset={sideOffset}
        className={cn(
          'z-[var(--cipher-z-tooltip)] max-w-xs rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)] px-2.5 py-1.5 text-xs text-[var(--cipher-text-primary)] shadow-[var(--cipher-shadow-md)]',
          className,
        )}
        {...props}
      />
    </RadixTooltip.Portal>
  );
}

/* === Dialog === */
export const Dialog = RadixDialog.Root;
export const DialogTrigger = RadixDialog.Trigger;
export const DialogClose = RadixDialog.Close;

export function DialogContent({
  className,
  children,
  ...props
}: ComponentPropsWithoutRef<typeof RadixDialog.Content>) {
  return (
    <RadixDialog.Portal>
      <RadixDialog.Overlay className="fixed inset-0 z-[var(--cipher-z-modal)] bg-[var(--cipher-backdrop)]" />
      <RadixDialog.Content
        className={cn(
          'fixed top-1/2 left-1/2 z-[var(--cipher-z-modal)] w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)] p-5 shadow-[var(--cipher-shadow-lg)] focus:outline-none',
          className,
        )}
        {...props}
      >
        {children}
        <RadixDialog.Close
          aria-label="Close dialog"
          className="absolute top-3.5 right-3.5 rounded-[var(--cipher-radius-xs)] p-1 text-[var(--cipher-text-secondary)] hover:bg-[var(--cipher-surface-elevated)] hover:text-[var(--cipher-text-primary)] focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </RadixDialog.Close>
      </RadixDialog.Content>
    </RadixDialog.Portal>
  );
}

export function DialogHeader({ className, ...props }: ComponentPropsWithoutRef<'div'>) {
  return <div className={cn('mb-3 space-y-1 pr-6', className)} {...props} />;
}

export function DialogTitle({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixDialog.Title>) {
  return (
    <RadixDialog.Title
      className={cn(
        'text-base font-semibold text-[var(--cipher-text-primary)]',
        className,
      )}
      {...props}
    />
  );
}

export function DialogDescription({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixDialog.Description>) {
  return (
    <RadixDialog.Description
      className={cn('text-xs text-[var(--cipher-text-secondary)]', className)}
      {...props}
    />
  );
}

export function DialogFooter({ className, ...props }: ComponentPropsWithoutRef<'div'>) {
  return (
    <div className={cn('mt-5 flex flex-wrap justify-end gap-2', className)} {...props} />
  );
}

/* === Confirmation Dialog (AlertDialog) === */
export interface ConfirmationDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  destructive?: boolean;
  onConfirm: () => void;
  children?: ReactNode;
}

export function ConfirmationDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  destructive = false,
  onConfirm,
  children,
}: ConfirmationDialogProps) {
  return (
    <RadixAlertDialog.Root open={open} onOpenChange={onOpenChange}>
      <RadixAlertDialog.Portal>
        <RadixAlertDialog.Overlay className="fixed inset-0 z-[var(--cipher-z-modal)] bg-[var(--cipher-backdrop)]" />
        <RadixAlertDialog.Content className="fixed top-1/2 left-1/2 z-[var(--cipher-z-modal)] w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)] p-5 shadow-[var(--cipher-shadow-lg)]">
          <RadixAlertDialog.Title className="text-base font-semibold text-[var(--cipher-text-primary)]">
            {title}
          </RadixAlertDialog.Title>
          <RadixAlertDialog.Description className="mt-1.5 text-sm text-[var(--cipher-text-secondary)]">
            {description}
          </RadixAlertDialog.Description>
          {children ? <div className="mt-3">{children}</div> : null}
          <div className="mt-5 flex justify-end gap-2">
            <RadixAlertDialog.Cancel asChild>
              <Button variant="secondary">{cancelLabel}</Button>
            </RadixAlertDialog.Cancel>
            <RadixAlertDialog.Action asChild>
              <Button
                variant={destructive ? 'destructive' : 'primary'}
                onClick={onConfirm}
              >
                {confirmLabel}
              </Button>
            </RadixAlertDialog.Action>
          </div>
        </RadixAlertDialog.Content>
      </RadixAlertDialog.Portal>
    </RadixAlertDialog.Root>
  );
}

/* === Dropdown Menu === */
export const DropdownMenu = RadixDropdownMenu.Root;
export const DropdownMenuTrigger = RadixDropdownMenu.Trigger;

export function DropdownMenuContent({
  className,
  sideOffset = 6,
  ...props
}: ComponentPropsWithoutRef<typeof RadixDropdownMenu.Content>) {
  return (
    <RadixDropdownMenu.Portal>
      <RadixDropdownMenu.Content
        sideOffset={sideOffset}
        className={cn(
          'z-[var(--cipher-z-popover)] min-w-[12rem] rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface)] p-1 text-[var(--cipher-text-primary)] shadow-[var(--cipher-shadow-md)]',
          className,
        )}
        {...props}
      />
    </RadixDropdownMenu.Portal>
  );
}

export function DropdownMenuItem({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixDropdownMenu.Item>) {
  return (
    <RadixDropdownMenu.Item
      className={cn(
        'flex cursor-pointer select-none items-center gap-2 rounded-[var(--cipher-radius-xs)] px-2.5 py-1.5 text-sm outline-none focus:bg-[var(--cipher-surface-hover)] data-[disabled]:pointer-events-none data-[disabled]:opacity-50',
        className,
      )}
      {...props}
    />
  );
}

export function DropdownMenuLabel({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixDropdownMenu.Label>) {
  return (
    <RadixDropdownMenu.Label
      className={cn(
        'px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--cipher-text-secondary)]',
        className,
      )}
      {...props}
    />
  );
}

export function DropdownMenuSeparator({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixDropdownMenu.Separator>) {
  return (
    <RadixDropdownMenu.Separator
      className={cn('my-1 h-px bg-[var(--cipher-border)]', className)}
      {...props}
    />
  );
}

/* === Tabs === */
export const Tabs = RadixTabs.Root;

export function TabsList({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixTabs.List>) {
  return (
    <RadixTabs.List
      className={cn(
        'inline-flex flex-wrap items-center gap-1 rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border)] bg-[var(--cipher-bg)] p-1',
        className,
      )}
      {...props}
    />
  );
}

export function TabsTrigger({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixTabs.Trigger>) {
  return (
    <RadixTabs.Trigger
      className={cn(
        'cursor-pointer rounded-[var(--cipher-radius-sm)] px-3 py-1.5 text-xs font-medium text-[var(--cipher-text-secondary)] transition-colors hover:text-[var(--cipher-text-primary)] focus-visible:outline-2 focus-visible:outline-[var(--cipher-focus-ring)] data-[state=active]:bg-[var(--cipher-surface)] data-[state=active]:font-semibold data-[state=active]:text-[var(--cipher-accent)] data-[state=active]:shadow-[var(--cipher-shadow-sm)]',
        className,
      )}
      {...props}
    />
  );
}

export function TabsContent({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixTabs.Content>) {
  return (
    <RadixTabs.Content
      className={cn('mt-3 focus-visible:outline-none', className)}
      {...props}
    />
  );
}

/* === Accordion === */
export const Accordion = RadixAccordion.Root;

export function AccordionItem({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixAccordion.Item>) {
  return (
    <RadixAccordion.Item
      className={cn('border-b border-[var(--cipher-border)]', className)}
      {...props}
    />
  );
}

export function AccordionTrigger({
  className,
  children,
  ...props
}: ComponentPropsWithoutRef<typeof RadixAccordion.Trigger>) {
  return (
    <RadixAccordion.Header className="flex">
      <RadixAccordion.Trigger
        className={cn(
          'flex flex-1 cursor-pointer items-center justify-between py-3 text-left text-sm font-medium text-[var(--cipher-text-primary)] transition-colors hover:text-[var(--cipher-accent)] [&[data-state=open]>svg]:rotate-180',
          className,
        )}
        {...props}
      >
        {children}
        <ChevronDown
          className="h-4 w-4 shrink-0 text-[var(--cipher-text-secondary)] transition-transform duration-[var(--cipher-duration-fast)]"
          aria-hidden="true"
        />
      </RadixAccordion.Trigger>
    </RadixAccordion.Header>
  );
}

export function AccordionContent({
  className,
  children,
  ...props
}: ComponentPropsWithoutRef<typeof RadixAccordion.Content>) {
  return (
    <RadixAccordion.Content
      className={cn('pb-3 text-sm text-[var(--cipher-text-secondary)]', className)}
      {...props}
    >
      {children}
    </RadixAccordion.Content>
  );
}
