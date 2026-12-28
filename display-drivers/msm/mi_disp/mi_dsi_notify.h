/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef _MI_DSI_NOTIFY_H_
#define _MI_DSI_NOTIFY_H_

#include <drm/mi_disp_notifier.h>
#include "../dsi/dsi_display.h"

/* Only the Renoir build links the Xiaomi notifier provider. Payload is
 * borrowed for the duration of the synchronous blocking notifier chain.
 */
static inline void mi_dsi_notify(struct dsi_display *display, unsigned long event, int value)
{
#if IS_ENABLED(CONFIG_DRM_RENOIR_PANEL_NOTIFY)
	struct mi_disp_notifier data = { .data = &value };

	if (!display || !display->display_type)
		return;
	data.disp_id = !strncmp(display->display_type, "primary", 7) ?
			MI_DISPLAY_PRIMARY : MI_DISPLAY_SECONDARY;
	mi_disp_notifier_call_chain(event, &data);
#endif
}

#endif
