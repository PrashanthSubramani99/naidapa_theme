from naidapa_theme.branding import get_app_name, get_favicon, get_logo

no_cache = 1


def get_context(context):
	# The Navbar Settings logo is the master switch for both the app logo and the
	# favicon; see naidapa_theme/branding.py. These run after
	# BaseTemplatePage.init_context(), so they also override the favicon that
	# Frappe's get_website_settings() put in the context.
	context["app_logo"] = get_logo()
	context["favicon"] = get_favicon()
	# Same resolver the desk uses. The old chain here ended in the literal
	# "Frappe" -- the framework's name, on the one page an unauthenticated
	# visitor sees.
	context["app_name"] = get_app_name()
	return context
