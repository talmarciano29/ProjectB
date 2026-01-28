from django.shortcuts import render
from django.db import connection


def dictfetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def home_view(request):
    return render(request, 'meetings_app/home.html')


def add_surveillance_view(request):
    return render(request, 'meetings_app/add_surveillance.html')


def resident_analysis_view(request):
    selected_location = request.GET.get("location")
    resident_id = request.GET.get("resident_id")
    results = []
    stats = {}


    with connection.cursor() as cursor:
        cursor.execute("SELECT DISTINCT location FROM Meetings")
        locations = [row[0] for row in cursor.fetchall()]


    if selected_location:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT DISTINCT rm.rID
                FROM ResidentsMeetings rm 
                JOIN Meetings m ON rm.mID = m.mID
                WHERE m.location = %s
                  AND rm.risk = 1
                  AND EXISTS (
                      SELECT 1
                      FROM Surveillance S
                      WHERE S.mID = m.mID
                  )
            """, [selected_location])
            results = dictfetchall(cursor)


    if resident_id:
        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT COUNT(DISTINCT S.vID) AS count
                FROM Surveillance S
                WHERE S.rID = %s
            """, [resident_id])
            stats['distinct_villains'] = dictfetchall(cursor)[0]['count']

            cursor.execute("""
                SELECT COUNT(*) AS count
                FROM ResidentsMeetings RM
                WHERE RM.rID = %s
                AND NOT EXISTS (
                    SELECT 1
                    FROM Surveillance S
                    WHERE S.mID = RM.mID AND S.rID = RM.rID
                )
            """, [resident_id])
            stats['no_follow_meetings'] = dictfetchall(cursor)[0]['count']

            cursor.execute("""
                SELECT S1.method
                FROM Surveillance S1
                JOIN ResidentsMeetings RM1 ON S1.mID = RM1.mID
                WHERE RM1.rID = %s
                  AND NOT EXISTS (
                      SELECT *
                      FROM Surveillance S2
                      JOIN ResidentsMeetings RM2 ON S2.mID = RM2.mID
                      WHERE RM2.rID = RM1.rID
                      GROUP BY S2.method
                      HAVING COUNT(*) > (
                          SELECT COUNT(*)
                          FROM Surveillance S3
                          JOIN ResidentsMeetings RM3 ON S3.mID = RM3.mID
                          WHERE RM3.rID = RM1.rID AND S3.method = S1.method
                      )
                         OR (COUNT(*) = (
                          SELECT COUNT(*)
                          FROM Surveillance S3
                          JOIN ResidentsMeetings RM3 ON S3.mID = RM3.mID
                          WHERE RM3.rID = RM1.rID AND S3.method = S1.method
                      ) AND S2.method < S1.method)
                  )
            """, [resident_id])
            result = dictfetchall(cursor)
            stats['most_used_method'] = result[0]['method'] if result else 'NA'

    return render(request, 'meetings_app/resident_analysis.html', {
        'locations': locations,
        'selected_location': selected_location,
        'results': results,
        'resident_id': resident_id,
        'stats': stats
    })



def query_results_view(request):

    with connection.cursor() as cursor:
        cursor.execute("""
                                SELECT
                      G.rID,
                      COUNT(*)        AS NumBM,
                      SUM(R.risk)     AS NumInRisk
                    FROM BusyMeetings      B
                    JOIN GoodResident      G ON G.mID = B.mID
                    JOIN ResidentsMeetings R ON R.rID = G.rID AND R.mID = G.mID
                    GROUP BY G.rID
                    HAVING COUNT(*) >= 5
                    ORDER BY NumInRisk DESC, G.rID ASC;
                            """)
        results_query1 = dictfetchall(cursor)

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT DMV.mID, S.vID
            FROM DMV
            JOIN Surveillance S ON S.mID = DMV.mID
            WHERE S.cLevel = (
                SELECT MAX(S1.cLevel)
                FROM Surveillance S1
                WHERE S1.mID = S.mID
            )
            GROUP BY DMV.mID, S.vID
        """)
        results_query2 = dictfetchall(cursor)

    return render(request, 'meetings_app/query_results.html', {
        'results': results_query1,
        'results_query2': results_query2
    })
