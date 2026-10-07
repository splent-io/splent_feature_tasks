// Entry point for splent_feature_planner_tasks frontend assets.
// Add your JavaScript here. Webpack compiles this into assets/dist/splent_feature_planner_tasks.bundle.js
//
// To load the compiled bundle in the product layout, register it in hooks.py:
//
//   from splent_framework.hooks.template_hooks import register_template_hook
//   from flask import url_for
//
//   def planner_tasks_scripts():
//       return '<script src="' + url_for("planner_tasks.assets", subfolder="dist", filename="splent_feature_planner_tasks.bundle.js") + '"></script>'
//
//   register_template_hook("layout.scripts", planner_tasks_scripts)
