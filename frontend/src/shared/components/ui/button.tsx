import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { Slot } from 'radix-ui';
import { cn } from '@/shared/utils/cn';

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-[var(--cipher-radius-sm)] text-sm font-medium transition-colors duration-[var(--cipher-duration-fast)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--cipher-focus-ring)] disabled:pointer-events-none disabled:opacity-50 cursor-pointer',
  {
    variants: {
      variant: {
        primary:
          'bg-[var(--cipher-accent)] text-[var(--cipher-text-inverse)] hover:bg-[var(--cipher-accent-hover)] font-semibold',
        secondary:
          'bg-[var(--cipher-surface-elevated)] text-[var(--cipher-text-primary)] border border-[var(--cipher-border-strong)] hover:bg-[var(--cipher-surface-hover)]',
        outline:
          'border border-[var(--cipher-border-strong)] bg-transparent text-[var(--cipher-text-primary)] hover:bg-[var(--cipher-surface-elevated)]',
        ghost:
          'bg-transparent text-[var(--cipher-text-secondary)] hover:bg-[var(--cipher-surface-elevated)] hover:text-[var(--cipher-text-primary)]',
        destructive:
          'bg-[var(--cipher-critical-subtle)] text-[var(--cipher-critical)] border border-[var(--cipher-critical)]/40 hover:bg-[var(--cipher-critical)]/20',
      },
      size: {
        sm: 'h-8 px-3 text-xs',
        md: 'h-9 px-4 text-sm',
        lg: 'h-10 px-5 text-sm',
        icon: 'h-9 w-9 p-0',
      },
    },
    defaultVariants: {
      variant: 'primary',
      size: 'md',
    },
  },
);

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, type = 'button', ...props }, ref) => {
    const Comp = asChild ? Slot.Root : 'button';
    return (
      <Comp
        ref={ref}
        type={asChild ? undefined : type}
        className={cn(buttonVariants({ variant, size }), className)}
        {...props}
      />
    );
  },
);
Button.displayName = 'Button';

export interface IconButtonProps extends Omit<ButtonProps, 'size' | 'children'> {
  'aria-label': string;
  icon: ReactNode;
}

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(
  ({ icon, variant = 'ghost', className, ...props }, ref) => (
    <Button ref={ref} variant={variant} size="icon" className={className} {...props}>
      {icon}
    </Button>
  ),
);
IconButton.displayName = 'IconButton';
