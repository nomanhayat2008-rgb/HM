from flask import session, request
from flask_socketio import emit
from extention import socketio, db
from model.Business_Admin import BusinessAdmin

# {admin_id: {socket_id, socket_id, ...}}
online_admins = {}


@socketio.on("admin_online")
def admin_online():

    admin_id = session.get("business_admin_id")

    if not admin_id:
        return

    admin = db.session.get(BusinessAdmin, admin_id)

    if not admin:
        return

    if admin_id not in online_admins:
        online_admins[admin_id] = set()

    online_admins[admin_id].add(request.sid)

    print("ADMIN ONLINE:", admin_id)

    emit(
        "admin_status_changed",
        {
            "admin_id": admin_id,
            "online": True
        },
        broadcast=True
    )


@socketio.on("get_admin_status") 
def get_admin_status():

    manager_id = session.get("Business_Manager_login")

    if not manager_id:
        return

    admins = BusinessAdmin.query.filter_by(
        business_manager_id=manager_id
    ).all()

    for admin in admins:

        is_online = bool(online_admins.get(admin.id))

        emit(
            "admin_status_changed",
            {
                "admin_id": admin.id,
                "online": is_online
            }
        )


@socketio.on("disconnect")
def disconnect():

    admin_id = session.get("business_admin_id")

    if not admin_id:
        return

    if admin_id not in online_admins:
        return

    online_admins[admin_id].discard(request.sid)

    if not online_admins[admin_id]:

        online_admins.pop(admin_id)

        emit(
            "admin_status_changed",
            {
                "admin_id": admin_id,
                "online": False
            },
            broadcast=True
        )

    print("ADMIN DISCONNECTED:", admin_id)