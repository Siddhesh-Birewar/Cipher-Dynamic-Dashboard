import { InformationCard } from '@/shared/components/data-display';
import { ErrorState, UnavailableState } from '@/shared/components/feedback';
import { WIDGET_REGISTRY, type WidgetRenderContext } from '../registry';

export function WidgetRenderer(ctx: WidgetRenderContext) {
  const { widget } = ctx;

  if (widget.status === 'UNAUTHORIZED') {
    return (
      <ErrorState
        key={widget.widget_id}
        title={widget.title}
        description={widget.empty_state_message}
      />
    );
  }

  const Component = WIDGET_REGISTRY[widget.widget_type];
  if (!Component || widget.status === 'UNSUPPORTED') {
    return (
      <InformationCard title={widget.title}>
        <UnavailableState
          title="Unsupported Widget Type"
          badgeText={widget.widget_type}
          reason={`Widget '${widget.widget_id}' (${widget.widget_type}) is not registered in the allowlisted UI registry and was safely isolated.`}
        />
      </InformationCard>
    );
  }

  if (
    widget.status === 'UNAVAILABLE' &&
    !widget.enabled &&
    widget.widget_type !== 'PREDICTION_AVAILABILITY'
  ) {
    return (
      <InformationCard title={widget.title}>
        <UnavailableState
          title={widget.title}
          badgeText="Unavailable"
          reason={widget.empty_state_message}
        />
      </InformationCard>
    );
  }

  return <Component {...ctx} />;
}
