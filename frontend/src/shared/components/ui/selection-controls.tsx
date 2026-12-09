import { type ComponentPropsWithoutRef } from 'react';
import { Check, ChevronDown, Circle } from 'lucide-react';
import {
  Checkbox as RadixCheckbox,
  RadioGroup as RadixRadioGroup,
  Select as RadixSelect,
  Separator as RadixSeparator,
  Switch as RadixSwitch,
} from 'radix-ui';
import { cn } from '@/shared/utils/cn';

export const Select = RadixSelect.Root;
export const SelectValue = RadixSelect.Value;
export const SelectGroup = RadixSelect.Group;

export function SelectTrigger({
  className,
  children,
  ...props
}: ComponentPropsWithoutRef<typeof RadixSelect.Trigger>) {
  return (
    <RadixSelect.Trigger
      className={cn(
        'flex h-9 w-full items-center justify-between gap-2 rounded-[var(--cipher-radius-sm)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] px-3 text-sm text-[var(--cipher-text-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--cipher-focus-ring)] disabled:cursor-not-allowed disabled:opacity-50 [&>span]:truncate',
        className,
      )}
      {...props}
    >
      {children}
      <RadixSelect.Icon asChild>
        <ChevronDown
          className="h-4 w-4 text-[var(--cipher-text-secondary)]"
          aria-hidden="true"
        />
      </RadixSelect.Icon>
    </RadixSelect.Trigger>
  );
}

export function SelectContent({
  className,
  children,
  position = 'popper',
  ...props
}: ComponentPropsWithoutRef<typeof RadixSelect.Content>) {
  return (
    <RadixSelect.Portal>
      <RadixSelect.Content
        position={position}
        className={cn(
          'z-[var(--cipher-z-tooltip)] max-h-72 min-w-[8rem] overflow-hidden rounded-[var(--cipher-radius-md)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-surface-elevated)] p-1 text-[var(--cipher-text-primary)] shadow-[var(--cipher-shadow-md)]',
          position === 'popper' &&
            'mt-1 w-[var(--radix-select-trigger-width)] max-w-[calc(100vw-2rem)]',
          className,
        )}
        {...props}
      >
        <RadixSelect.Viewport className="p-0.5">{children}</RadixSelect.Viewport>
      </RadixSelect.Content>
    </RadixSelect.Portal>
  );
}

export function SelectItem({
  className,
  children,
  ...props
}: ComponentPropsWithoutRef<typeof RadixSelect.Item>) {
  return (
    <RadixSelect.Item
      className={cn(
        'relative flex w-full cursor-pointer select-none items-center rounded-[var(--cipher-radius-xs)] py-1.5 pr-8 pl-2.5 text-sm outline-none focus:bg-[var(--cipher-surface-hover)] data-[disabled]:pointer-events-none data-[disabled]:opacity-50',
        className,
      )}
      {...props}
    >
      <RadixSelect.ItemText>{children}</RadixSelect.ItemText>
      <span className="absolute right-2 flex h-3.5 w-3.5 items-center justify-center">
        <RadixSelect.ItemIndicator>
          <Check className="h-3.5 w-3.5 text-[var(--cipher-accent)]" aria-hidden="true" />
        </RadixSelect.ItemIndicator>
      </span>
    </RadixSelect.Item>
  );
}

export function Checkbox({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixCheckbox.Root>) {
  return (
    <RadixCheckbox.Root
      className={cn(
        'peer h-4 w-4 shrink-0 rounded-[var(--cipher-radius-xs)] border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] text-[var(--cipher-text-inverse)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--cipher-focus-ring)] disabled:cursor-not-allowed disabled:opacity-50 data-[state=checked]:border-[var(--cipher-accent)] data-[state=checked]:bg-[var(--cipher-accent)]',
        className,
      )}
      {...props}
    >
      <RadixCheckbox.Indicator className="flex items-center justify-center">
        <Check className="h-3 w-3 stroke-[3]" aria-hidden="true" />
      </RadixCheckbox.Indicator>
    </RadixCheckbox.Root>
  );
}

export function RadioGroup({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixRadioGroup.Root>) {
  return <RadixRadioGroup.Root className={cn('grid gap-2', className)} {...props} />;
}

export function RadioGroupItem({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixRadioGroup.Item>) {
  return (
    <RadixRadioGroup.Item
      className={cn(
        'h-4 w-4 rounded-full border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] text-[var(--cipher-accent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--cipher-focus-ring)] disabled:cursor-not-allowed disabled:opacity-50 data-[state=checked]:border-[var(--cipher-accent)]',
        className,
      )}
      {...props}
    >
      <RadixRadioGroup.Indicator className="flex items-center justify-center">
        <Circle className="h-2 w-2 fill-current" aria-hidden="true" />
      </RadixRadioGroup.Indicator>
    </RadixRadioGroup.Item>
  );
}

export function Switch({
  className,
  ...props
}: ComponentPropsWithoutRef<typeof RadixSwitch.Root>) {
  return (
    <RadixSwitch.Root
      className={cn(
        'peer inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full border border-[var(--cipher-border-strong)] bg-[var(--cipher-bg)] transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--cipher-focus-ring)] disabled:cursor-not-allowed disabled:opacity-50 data-[state=checked]:border-[var(--cipher-accent)] data-[state=checked]:bg-[var(--cipher-accent)]',
        className,
      )}
      {...props}
    >
      <RadixSwitch.Thumb className="pointer-events-none block h-3.5 w-3.5 translate-x-0.5 rounded-full bg-[var(--cipher-text-primary)] transition-transform data-[state=checked]:translate-x-4 data-[state=checked]:bg-[var(--cipher-text-inverse)]" />
    </RadixSwitch.Root>
  );
}

export function Separator({
  className,
  orientation = 'horizontal',
  decorative = true,
  ...props
}: ComponentPropsWithoutRef<typeof RadixSeparator.Root>) {
  return (
    <RadixSeparator.Root
      decorative={decorative}
      orientation={orientation}
      className={cn(
        'shrink-0 bg-[var(--cipher-border)]',
        orientation === 'horizontal' ? 'h-px w-full' : 'h-full w-px',
        className,
      )}
      {...props}
    />
  );
}
