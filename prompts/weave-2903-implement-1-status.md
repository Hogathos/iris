Agent: codex

Prompt: weave-2903-implement-1-codex-prompt.md

Started: 2026-12-11T10:30:21.849Z

Last updated: 2026-12-11T10:32:21.880Z

State: running

    	"weave-os/router/internal/dispatch"
    	"weave-os/router/internal/ingress"
    	"weave-os/router/internal/providers"
    	"weave-os/router/internal/requestcontext"
    	"weave-os/router/internal/router"
    	"weave-os/router/internal/telemetry"
    	"weave-os/router/internal/translate"
    	"weave-os/router/internal/translate/toolcheck"
    	providerusage "weave-os/router/internal/usage"
    
    	"github.com/tidwall/sjson"
    )
    
    type chatAttemptDeps struct {
    	request              *http.Request
    	svc                  *Service
    	isResponses          bool
    	responseSwitch       *responseProtocolSwitch
    	facts                requestcontext.RequestFacts
    	responsesNotices     *requestNoticeStream
    	responsesPreludeBuf  *preludeBuffer
    	env                  *translate.RequestEnvelope
    	responseWriter       http.ResponseWriter
    	responsesBody        []byte
    	log                  *slog.Logger
    	fastServed           *bool
    	routeRes             *routingpolicy.TurnRoute
    	makeMarkerSink       func(notice translate.RouterNotice) (http.ResponseWriter, error)
    	cyberRetryArmed      *bool
    	preOutputRescueArmed *bool
    	extractor            **telemetry.UsageExtractor
    	toolValidator        *toolcheck.Validator
    	responsesWriter      *translate.ResponsesWriter
    	preludeBuf           *preludeBuffer
    	sink                 http.ResponseWriter
    	respSummary          *translate.ResponseSummary
    	nativeRespSummary    *bool
    	cyberRefusalSeen     *bool
    	responsesEndpointKey string
    	crossFormat          *bool
    }
    
    func prepareResponsesTargetNotice(ctx context.Context, deps chatAttemptDeps, target router.Decision, targetMarker string, targetNotice translate.RouterNotice, fundingCtx context.Context) error {
    	if !deps.isResponses || targetMarker == "" || deps.responseSwitch.passthrough() && !requestcontext.SupportsResponsesTerminalSurfaces(deps.facts.Client.ClientApp) {
    		return nil
    	}
    	if fundingPending(fundingCtx, seatAdmissionOf(deps.svc), target.Provider, target.Model) {
    		targetNotice = deps.responsesNotices.withheldSelection(targetNotice, deps.responsesPreludeBuf)
    	}
    
